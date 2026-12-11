"""Hidden browser: Playwright driving the Microsoft Edge that is already on Windows."""
import asyncio
import logging
import os
import sys

from .net import UA

log = logging.getLogger("careerpulse.browser")

BLOCK_TYPES = {"image", "media", "font"}


def _channels():
    forced = os.environ.get("CAREERPULSE_BROWSER_CHANNEL")
    if forced is not None:
        return [forced or None]
    if sys.platform == "win32":
        return ["msedge", "chrome"]
    return [None, "chrome", "msedge"]


class Browser:
    """Async context manager. If no browser can start, .error says why and pages fail softly."""

    def __init__(self, tabs=4):
        self.sem = asyncio.Semaphore(tabs)
        self.error = ""
        self.channel = None
        self._pw = self._browser = self.ctx = None

    async def __aenter__(self):
        try:
            from playwright.async_api import async_playwright
        except Exception as x:  # noqa: BLE001
            self.error = f"Hidden browser not available ({type(x).__name__})"
            return self
        try:
            self._pw = await async_playwright().start()
        except Exception as x:  # noqa: BLE001
            self.error = f"Hidden browser could not start ({type(x).__name__}: {str(x)[:120]})"
            return self
        last = ""
        for ch in _channels():
            try:
                self._browser = await self._pw.chromium.launch(channel=ch, headless=True)
                self.channel = ch or "chromium"
                break
            except Exception as x:  # noqa: BLE001
                last = str(x).splitlines()[0][:160] if str(x) else type(x).__name__
                log.info("browser channel %s failed: %s", ch, last)
        if not self._browser:
            log.warning("no browser could start: %s", last)
            self.error = "Microsoft Edge could not be started for hidden reading, so Technopark and pages that need a browser were skipped"
            return self
        self.ctx = await self._browser.new_context(
            ignore_https_errors=True, user_agent=UA, locale="en-IN",
            viewport={"width": 1366, "height": 900})

        async def _route(route):
            if route.request.resource_type in BLOCK_TYPES:
                await route.abort()
            else:
                await route.continue_()

        await self.ctx.route("**/*", _route)
        log.info("hidden browser started with %s", self.channel)
        return self

    async def __aexit__(self, *exc):
        for closer in (self.ctx, self._browser):
            try:
                if closer:
                    await closer.close()
            except Exception:  # noqa: BLE001
                pass
        try:
            if self._pw:
                await self._pw.stop()
        except Exception:  # noqa: BLE001
            pass

    @property
    def ok(self):
        return self.ctx is not None

    async def read(self, url, wait_ms=3000, timeout=30000):
        """Return dict(html, frames=[html...], text, error)."""
        if not self.ok:
            return {"html": "", "frames": [], "text": "", "error": self.error or "No hidden browser"}
        async with self.sem:
            page = await self.ctx.new_page()
            try:
                resp = await page.goto(url, timeout=timeout, wait_until="domcontentloaded")
                await page.wait_for_timeout(wait_ms)
                html = await page.content()
                text = await page.inner_text("body")
                frames = []
                for fr in page.frames[1:]:
                    try:
                        fh = await fr.content()
                        ft = await fr.inner_text("body")
                        frames.append(fh)
                        text += "\n" + ft
                    except Exception:  # noqa: BLE001
                        pass
                status = resp.status if resp else None
                return {"html": html, "frames": frames, "text": text, "error": "",
                        "status": status, "final_url": page.url}
            except Exception as x:  # noqa: BLE001
                msg = str(x).splitlines()[0][:140] if str(x) else type(x).__name__
                if "Timeout" in msg or "timeout" in msg:
                    msg = "The page took too long to load"
                elif "navigating" in msg:
                    msg = "The page kept reloading while it was being read"
                return {"html": "", "frames": [], "text": "", "error": msg}
            finally:
                try:
                    await page.close()
                except Exception:  # noqa: BLE001
                    pass

    async def new_page(self):
        return await self.ctx.new_page()
