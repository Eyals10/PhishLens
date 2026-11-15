from links import domain_in_text, extract_links, host_of


def test_extract_links_text_and_entities():
    html = '<p>Hi</p><a href="https://x.com/a?b=1&amp;c=2">Click <b>here</b></a>'
    assert extract_links(html) == [("https://x.com/a?b=1&c=2", "Click here")]


def test_unclosed_links_are_still_found():
    # Browsers show both: the next <a> closes the first, the end of the email closes the last.
    html = '<a href="https://a.com">one<a href="https://b.com">two'
    assert extract_links(html) == [("https://a.com", "one"), ("https://b.com", "two")]


def test_plain_text_addresses_count_as_links():
    url = "https://paypa1-secure.com/login"
    html = f'<p>Log in at {url} today</p><a href="https://x.com">https://x.com</a>'
    assert extract_links(html) == [(url, url), ("https://x.com", "https://x.com")]  # link text isn't counted twice


def test_typed_out_www_addresses_count_as_links():
    assert extract_links("<p>Log in at www.evil.com today</p>") == [("http://www.evil.com", "www.evil.com")]


def test_second_href_is_ignored_like_browsers_do():
    html = '<a href="https://evil.com" href="https://paypal.com">paypal.com</a>'
    assert extract_links(html) == [("https://evil.com", "paypal.com")]


def test_backslashes_and_missing_slashes_read_like_browsers_do():
    for href in (r"https://evil.com\@paypal.com", r"https:\\evil.com", "https:evil.com", "HTTPS:///evil.com"):
        [(link, _)] = extract_links(f'<a href="{href}">x</a>')
        assert host_of(link) == "evil.com", href


def test_host_of():
    assert host_of("https://Mail.PayPal.com:443/x") == "mail.paypal.com"
    assert host_of("https://paypal.com@evil.ru/login") == "evil.ru"  # the "@" trick
    assert host_of("mailto:a@b.com") == ""
    assert host_of("javascript:alert(1)") == ""


def test_domain_in_text():
    assert domain_in_text("www.chase.com") == "chase.com"
    assert domain_in_text("https://chase.com/login") == "chase.com"
    assert domain_in_text("Click here") == ""
    assert domain_in_text("invoice.pdf") == ""
