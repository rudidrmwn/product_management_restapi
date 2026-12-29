from pydantic import BaseModel


class ErrorOut(BaseModel):
    success: bool = False
    message: str
    errors: dict[str, list[str]] | None = None


INFO = {400: "Validasi gagal", 401: "Token tidak ada atau salah",
        404: "Produk tidak ditemukan", 429: "Terlalu banyak request"}


def errors(*codes: int):
    return {c: {"model": ErrorOut, "description": INFO[c]} for c in codes}
