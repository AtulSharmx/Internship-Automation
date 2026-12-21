import asyncio

import httpx

from app.engines import add_engine_paths

add_engine_paths()

from app.hn_hiring import HackerNewsSource, fetch_hiring, parse_post


def test_pipe_format_post_gives_company_and_its_site():
    html = (
        "Quill | Backend Engineer | Remote (US) | Full-time<p>We turn notes into tasks. "
        '<a href="https:&#x2F;&#x2F;quill.app&#x2F;careers" rel="nofollow">https://quill.app/careers</a>'
    )
    post = parse_post(html, "123")
    assert post is not None
    assert (post.name, post.domain) == ("Quill", "quill.app")
    assert post.website == "https://quill.app"
    assert post.post_url == "https://news.ycombinator.com/item?id=123"


def test_job_board_and_social_links_are_skipped_for_the_company_site():
    html = (
        "Ferrous | Rust Dev | Berlin<p>Apply: https://jobs.lever.co/ferrous/1 "
        "or see https://github.com/ferrous and https://www.ferrous.dev"
    )
    post = parse_post(html, "1")
    assert post is not None and post.domain == "ferrous.dev"


def test_a_post_with_only_a_job_board_link_is_skipped():
    assert parse_post("Acme | SWE | NYC<p>https://boards.greenhouse.io/acme/jobs/1", "1") is None


def test_a_post_without_a_link_or_name_is_skipped():
    assert parse_post("We are hiring! Email me.", "1") is None
    assert parse_post("<p>https://acme.io", "1") is None


def _api(threads, comments):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("search_by_date"):
            return httpx.Response(200, json={"hits": [{"objectID": t} for t in threads]})
        story = request.url.params["tags"].split("story_")[1]
        return httpx.Response(200, json={"hits": comments.get(story, [])})

    return httpx.MockTransport(handler)


def test_fetch_reads_the_top_level_posts_of_the_latest_threads():
    comments = {
        "900": [
            {"objectID": "1", "parent_id": 900, "comment_text": "Quill | SWE<p>https://quill.app"},
            {"objectID": "2", "parent_id": 1, "comment_text": "Reply | x<p>https://reply.io"},
        ],
        "800": [{"objectID": "3", "parent_id": 800, "comment_text": "Old | SWE<p>https://old.io"}],
    }
    posts = asyncio.run(fetch_hiring(transport=_api(["900", "800"], comments)))
    assert [p.domain for p in posts] == ["quill.app", "old.io"]


class _Verifier:
    def __init__(self, bad=()):
        self.bad, self.checked = set(bad), []

    async def verify(self, url, *, company_name=""):
        from startup_agent.models import WebsiteStatus
        from startup_agent.verify import WebsiteCheck

        self.checked.append(url)
        status = WebsiteStatus.UNREACHABLE if url in self.bad else WebsiteStatus.VERIFIED
        return WebsiteCheck(status, final_url=url, reason="test")


def test_next_batch_skips_seen_domains_checks_websites_and_fetches_once():
    comments = {
        "900": [
            {
                "objectID": str(i),
                "parent_id": 900,
                "comment_text": f"Co{i} | SWE<p>https://co{i}.io",
            }
            for i in range(5)
        ]
    }
    calls = []
    transport = _api(["900"], comments)

    async def counting(request):
        calls.append(request.url.path)
        return await transport.handle_async_request(request)

    verifier = _Verifier(bad={"https://co2.io"})
    source = HackerNewsSource(verifier, transport=httpx.MockTransport(counting))
    first = asyncio.run(source.next_batch(2, skip=lambda d: d == "co0.io"))
    assert [c.name for c in first] == ["Co1", "Co3"]  # co0 seen, co2's site is down
    assert first[0].source_name == "hacker news" and first[0].website == "https://co1.io"
    second = asyncio.run(source.next_batch(5, skip=lambda d: False))
    assert [c.name for c in second] == ["Co4"]  # nothing is checked twice in one run
    assert len([p for p in calls if p.endswith("search_by_date")]) == 1


def test_a_link_that_is_not_the_companys_own_site_is_not_used():
    # Live posts linked a booking page, a form tool or Wikipedia as the only site.
    assert parse_post("MANI | Founding Engineer<p>Book a chat: https://cal.com/mani", "1") is None
    assert parse_post("Qualcomm | DSP<p>https://en.wikipedia.org/wiki/Qualcomm", "1") is None
    assert parse_post("SEEKING WORK | Remote<p>https://naturespen.com", "1") is None


def test_the_site_matching_the_company_name_wins_over_other_links():
    html = "Acme Robotics (YC W24) | ML Eng<p>Demo https://youtu.be/x - apply at https://acmerobotics.ai/jobs"
    post = parse_post(html, "1")
    assert post is not None and (post.name, post.domain) == ("Acme Robotics", "acmerobotics.ai")


def test_careers_subdomains_become_the_company_domain():
    post = parse_post("CNH | Engineer<p>https://join.cnh.com/role/1", "1")
    assert post is not None and post.domain == "cnh.com"
    assert parse_post("Bechtel | Eng<p>https://bechtel.jobs.hr.cloud.sap/x", "1") is None
