from datetime import date

from careerpulse import firms, parks
from careerpulse.dates import labelled_dates, relative_date
from careerpulse.textutil import soup_of

INFOPARK_CARD = """
<div class="job-area"><a href="/company-jobs/details/312/27163">
<p class="comp-name">B2B Content Specialist</p><p class="job-comp-name">2Base Technologies Pvt Ltd</p>
<ul class="job-meta-row"><li><span>1 - 3 Years</span></li><li>Posted on: 03-12-2026</li>
<li>Last date: 20-12-2026</li></ul></a></div>"""

CYBERPARK_LI = """<ul><li class="job_listing"><a href="https://cyberparks.in/job/sales-executive-12/">
<div class="position"><h3>Sales Executive</h3><div class="company"><strong>Acme Soft</strong></div></div>
<ul class="meta"><li class="date"><time datetime="2026-12-05">Posted 6 days ago</time></li></ul></a></li></ul>"""

TECHNOPARK_ARTICLE = """<article class="tp-v2"><img alt="Zeta Labs logo"><h2>HR Executive</h2>
<span>Posted on 02 Dec 2026</span><span>Closing date 18 Dec 2026</span>
<a href="/job-details/9981">View</a></article>"""


def test_infopark_card():
    j = parks._infopark_card(soup_of(INFOPARK_CARD).select_one("div.job-area"))
    assert j.title == "B2B Content Specialist"
    assert j.company == "2Base Technologies Pvt Ltd"
    assert j.experience == "1 - 3 Years"
    assert j.link == "https://infopark.in/company-jobs/details/312/27163"
    assert (j.posted, j.closing) == ("2026-12-03", "2026-12-20")


def test_cyberpark_item():
    j = parks._cyberpark_item(soup_of(CYBERPARK_LI).select_one("li.job_listing"))
    assert (j.title, j.company, j.posted) == ("Sales Executive", "Acme Soft", "2026-12-05")


def test_technopark_article():
    [j] = parks._technopark_cards(TECHNOPARK_ARTICLE)
    assert (j.title, j.company) == ("HR Executive", "Zeta Labs")
    assert j.link == "https://technopark.in/job-details/9981"
    assert (j.posted, j.closing) == ("2026-12-02", "2026-12-18")


def test_dates():
    assert labelled_dates("Apply by Dec 21, 2026") == ("", "2026-12-21")
    assert relative_date("Posted 3 days ago", date(2026, 12, 11)) == date(2026, 12, 8)


FIRM_PAGE = """<html><body><nav><a href="/careers">Careers</a><a href="/finance">Finance</a></nav>
<h1>Join our team</h1><p>Life at Acme</p>
<div class="job-title"><a href="/jobs/101">Marketing Executive - Kochi</a></div>
<div class="job-title"><a href="/jobs/102">Senior Java Developer</a></div>
<h3>Accounts Trainee</h3><a href="/apply">Apply now</a>
<li>Channel Partner</li></body></html>"""


def test_firm_titles():
    titles = dict(firms.extract_titles(FIRM_PAGE, "https://acme.example/careers"))
    assert "Marketing Executive - Kochi" in titles
    assert titles["Marketing Executive - Kochi"] == "https://acme.example/jobs/101"
    assert "Accounts Trainee" in titles
    assert "Senior Java Developer" in titles          # a title; the function filter drops it later
    assert "Finance" not in titles and "Careers" not in titles and "Channel Partner" not in titles


def test_ats_links():
    html = '<a href="https://acme.wd3.myworkdayjobs.com/en-US/External">Search jobs</a>'
    assert firms.ats_links(html, "https://acme.com/careers") == ["https://acme.wd3.myworkdayjobs.com/en-US/External"]


def test_india_filter():
    assert firms._india_ok("Bengaluru, Karnataka")
    assert firms._india_ok("3 Locations")
    assert not firms._india_ok("Dallas, TX")


def test_roster_loads():
    emps = firms.load_employers()
    assert len(emps) == 338
    assert all(e["careers_url"].startswith("http") for e in emps)


def test_follow_link():
    html = ('<a href="/about">About</a><a href="https://www.linkedin.com/company/x/jobs">LinkedIn</a>'
            '<a href="/careers/openings">View current openings</a>')
    assert firms.follow_link(html, "https://www.acme.com/careers") == "https://www.acme.com/careers/openings"
    html2 = '<a href="/x">Jobs</a><a href="https://acme.darwinbox.in/ms/candidate/careers">Search</a>'
    assert firms.follow_link(html2, "https://acme.com/careers") == "https://acme.darwinbox.in/ms/candidate/careers"
