from app.core import newsfeed as nf

LONG = b"""<rss version="2.0"><channel><item><title>T</title><description>""" + b"x" * 900 + b"""</description></item></channel></rss>"""


def test_summary_length_is_configurable():
    assert len(nf.parse_feed(LONG)[0]["summary"]) == 300
    assert len(nf.parse_feed(LONG, 10, 800)[0]["summary"]) == 800


def test_ssl_context_is_either_the_default_or_a_verifying_one():
    ctx = nf._ssl_context()
    assert ctx is None or int(ctx.verify_mode) == 2
