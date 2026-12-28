"""Generate the public profile dashboard with the GitHub GraphQL API."""
from collections import Counter
from html import escape
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

QUERY = """
query($cursor:String) {
  user(login:"Durel1") {
    followers { totalCount }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays {
        contributionCount weekday date
      } } }
    }
    repositories(first:50, after:$cursor, ownerAffiliations:[OWNER],
                 privacy:PUBLIC, isFork:false) {
      pageInfo { endCursor hasNextPage }
      nodes { stargazerCount languages(first:100) { edges { size node { name } } } }
    }
  }
}
"""


def collect():
    cursor = None
    repos = []
    while True:
        body = json.dumps(dict(query=QUERY, variables=dict(cursor=cursor))).encode()
        request = Request("https://api.github.com/graphql", body, {
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "Content-Type": "application/json"})
        with urlopen(request, timeout=40) as response:
            result = json.load(response)
        if result.get("errors"):
            raise ValueError(result["errors"])
        user = result["data"]["user"]
        group = user["repositories"]
        repos.extend(group["nodes"])
        if not group["pageInfo"]["hasNextPage"]:
            return user, repos
        cursor = group["pageInfo"]["endCursor"]


def draw(user, repos):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = calendar["weeks"]
    langs = Counter()
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            langs[edge["node"]["name"]] += edge["size"]
    total = sum(langs.values())
    top = langs.most_common(5)
    if len(langs) > 5:
        top.append(("Other", total - sum(size for _, size in top)))
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="434" viewBox="0 0 1000 434" font-family="Arial,sans-serif">',
           '<title>Public repositories, language mix by bytes and contribution calendar</title>',
           '<rect width="1000" height="434" fill="#09182a" rx="22"/>',
           '<style>@keyframes scan{from{transform:translateX(0)}to{transform:translateX(900px)}} @media(prefers-reduced-motion:no-preference){#scan{animation:scan 12s ease-in-out infinite alternate}}</style>']
    def label(x,y,s,size=17,color="#b2c7dc"):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}">{escape(str(s))}</text>')
    def rect(x,y,w,h,color):
        out.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" rx="3" fill="{color}"/>')
    for i,(name,n) in enumerate([("Contributions · 1 yr",calendar["totalContributions"]),
                                  ("Public repos",len(repos)),("Stars",sum(r["stargazerCount"] for r in repos)),
                                  ("Followers",user["followers"]["totalCount"])]):
        x = 40 + i*240
        label(x,51,n,35,"#f1f8ff")
        label(x,78,name)
    x = 40
    for i,(name,size) in enumerate(top):
        color = ["#54ded6","#70acff","#b09bff","#ffc56e","#ff8c91","#95aabd"][i]
        w = 920*size/total
        rect(x,107,w,13,color)
        x += w
        col,row = i%3,i//3
        rect(40+col*310,145+row*30,12,12,color)
        label(62+col*310,157+row*30,f"{name}  {size/total:.1%}")
    label(40,235,"CONTRIBUTIONS",16,"#54ded6")
    label(700,235,weeks[0]["contributionDays"][0]["date"]+"   —   "+weeks[-1]["contributionDays"][-1]["date"],16)
    for i,week in enumerate(weeks):
        for day in week["contributionDays"]:
            n = day["contributionCount"]
            rect(40+i*920/len(weeks),254+day["weekday"]*18,15,15,
                 ["#20344b","#16616d","#138687","#22bcaf","#78f8dc"][sum(n>=v for v in (1,3,6,10))])
    out.append('<rect id="scan" x="40" y="250" width="16" height="131" rx="4" fill="#ffffff" opacity=".14"/>')
    label(40,410,"Public, non-fork repositories  ·  Languages by code size",15)
    label(726,410,"Daily contributions",14)
    for i,color in enumerate(["#20344b","#16616d","#138687","#22bcaf","#78f8dc"]):
        rect(859+i*21,398,14,14,color)
    return "\n".join(out+["</svg>"])


if __name__ == "__main__":
    Path("activity.svg").write_text(draw(*collect()), encoding="utf-8")
