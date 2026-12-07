def test_new_user_gets_default_categories(client, auth_headers):
    headers = auth_headers("a@example.com")

    response = client.get("/categories", headers=headers)

    assert response.status_code == 200
    assert len(response.json()) == 6


def test_create_category_with_invalid_color(client, auth_headers):
    headers = auth_headers("a@example.com")

    response = client.post(
        "/categories",
        json={"name": "Pets", "type": "expense", "color": "azul"},
        headers=headers,
    )

    assert response.status_code == 422


def test_user_cannot_access_another_users_category(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    category_id = client.get("/categories", headers=headers_a).json()[0]["id"]
    url = f"/categories/{category_id}"

    assert client.get(url, headers=headers_b).status_code == 404
    assert client.patch(url, json={"name": "X"}, headers=headers_b).status_code == 404
    assert client.delete(url, headers=headers_b).status_code == 404
    assert client.get(url, headers=headers_a).status_code == 200