# Products REST API (FastAPI)

    cp .env.example .env
    # isi JWT_SECRET di .env, contoh: openssl rand -hex 32
    sed -i '/^JWT_SECRET=/d' .env
    printf '\nJWT_SECRET=%s\n' "$(openssl rand -hex 32)" >> .env
    docker compose up -d --build

API: http://localhost:8081/api — dokumentasi interaktif: http://localhost:8081/docs

Tes: `pip install -r requirements.txt pytest && python -m pytest`

Cache dan rate limit disimpan di memori, jadi jalankan 1 worker saja (gunakan Redis jika lebih).

## Tampilan Swagger UI

![Daftar endpoint Auth dan Products di Swagger UI](docs/swagger.png)
