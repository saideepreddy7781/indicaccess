from local import create


def test_loopback_boundary():
    app = create("Demo", "#123456", "D")

    @app.post("/change")
    def change():
        return "ok"

    c = app.test_client()
    url = "http://127.0.0.1:8700"
    assert c.post("/change", base_url=url).status_code == 403
    assert (
        c.post("/change", base_url=url, headers={"Origin": "https://example.org"}).status_code
        == 403
    )
    assert (
        c.post(
            "/change", base_url=url, headers={"Origin": url, "Sec-Fetch-Site": "same-site"}
        ).status_code
        == 403
    )
    assert c.post("/change", base_url=url, headers={"Origin": url}).status_code == 200
