"""Reference rules for the CareerPulse desktop app filter (11 Dec 2026).
Keeps business roles for PGDM/MBA students; see DESKTOP_APP_BRIEF.md.
Run: python3 classify.py jobs.json  (a list of {"title","company","src","exp"})
"""
import re, json, collections
F = {
 'Sales & business development': r"\bsales\b|business development|\bbde\b|\bbdm\b|\bbdr\b|\bsdr\b|pre-?sales|inside sales|account (manager|executive)|key account|client acquisition|lead generation|channel (sales|partner)|customer success|relationship (manager|executive)|business associate",
 'Marketing': r"marketing|\bseo\b|\bsem\b|social media|\bbrand|content (strategist|marketer)|growth (hacker|manager|marketer)|campaign|market research|public relations|\bpr (executive|manager)|communications? (executive|manager|specialist)",
 'Finance & accounts': r"financ|account(ant|s|ing)\b|audit|\btax|treasury|fp&a|invest|credit|payroll|billing|accounts? (payable|receivable)|controller|\bca\b|chartered",
 'HR': r"\bhr\b|\bhrbp\b|human resource|talent acquisition|recruit|people (ops|operations|partner)|learning (and|&) development|\bl&d\b",
 'Operations & supply chain': r"operations|supply chain|logistic|procure|purchase|vendor|inventory|warehouse|back ?office|process (associate|executive)|admin(istration|istrative)? (executive|officer|assistant)|office (admin|manager|executive)|project coordinator|coordinator",
 'Strategy & consulting': r"strateg|management consult|business consultant|business analyst|corporate development|chief of staff|business planning|\bm&a\b",
}
TECH = r"devops|dev ops|it operations|techops|network|\bsre\b|developer|engineer|programmer|\bqa\b|tester|testing|data scien|machine learning|\bai\b|\bml\b|\bsap\b|salesforce|cloud|\bui\b|\bux\b|designer|full ?stack|front ?end|back ?end|java|python|\.net|php|react|angular|android|ios|flutter|node|architect|technical|security|system admin|database"
ENTRY = r"intern|trainee|fresher|graduate|junior|jr\.?\b|associate|executive|entry"
def classify(title):
    t=title.lower()
    hits=[f for f,rx in F.items() if re.search(rx,t)]
    if not hits: return None
    if re.search(TECH,t): return None   # engineering/developer/technical titles are never kept
    return hits[0]
if __name__=='__main__':
    import sys
    jobs=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'jobs.json'))
    keep=[]
    for j in jobs:
        f=classify(j['title'])
        if f: j['function']=f; j['entry']=bool(re.search(ENTRY,j['title'].lower()) or re.match(r'0',j['exp'] or 'x')); keep.append(j)
    print('total',len(jobs),'kept',len(keep))
    by=collections.Counter(j['function'] for j in keep)
    for f in F: print(f'{by[f]:4d}  {f}')
    print('entry-level among kept:',sum(j['entry'] for j in keep))
    for s in ['Infopark','Technopark','Cyberpark']:
        print(s, sum(1 for j in jobs if j['src']==s), '->', sum(1 for j in keep if j['src']==s))
        for j in keep: print(f"  [{j['function'][:10]}] {j['title']} — {j['company']} ({j['src']}, {j['exp']})")
