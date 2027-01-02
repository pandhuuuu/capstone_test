import json
import re
import threading
import time
import uuid
from typing import Any, Optional

import requests
from django.conf import settings


class SanityError(Exception):
    """Error saat berkomunikasi dengan Sanity HTTP API."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


def make_id(prefix: str, raw_value: Optional[str] = None) -> str:
    """
    Menghasilkan document _id yang aman untuk Sanity (hanya [a-zA-Z0-9_-], tanpa titik).
    """
    clean_prefix = re.sub(r"[^a-zA-Z0-9_-]+", "-", prefix.strip().lower()).strip("-")
    if raw_value:
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(raw_value).strip().lower()).strip("-")
        slug = re.sub(r"-{2,}", "-", slug)
        return f"{clean_prefix}-{slug}"[:120]
    return f"{clean_prefix}-{uuid.uuid4().hex[:12]}"


def ref(doc_id: str) -> dict[str, str]:
    return {"_type": "reference", "_ref": doc_id}


def keyed_ref(doc_id: str, key: Optional[str] = None) -> dict[str, str]:
    return {
        "_type": "reference",
        "_ref": doc_id,
        "_key": key or re.sub(r"[^a-zA-Z0-9_-]", "", doc_id)[:32] or uuid.uuid4().hex[:12],
    }


def _attach_template_ids(obj: Any) -> Any:
    """Menyalin `_id` -> `id` secara rekursif agar aman diakses di Django Templates."""
    if isinstance(obj, list):
        return [_attach_template_ids(item) for item in obj]
    if isinstance(obj, dict):
        if "_id" in obj and "id" not in obj:
            obj["id"] = obj["_id"]
        for key, val in obj.items():
            if isinstance(val, (dict, list)):
                obj[key] = _attach_template_ids(val)
    return obj


class SanityClient:
    """
    Klien HTTP ringan untuk Sanity CMS (GROQ Query API & Mutations API).
    Dirancang tanpa dependensi berat agar optimal di serverless Vercel.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        dataset: Optional[str] = None,
        api_version: Optional[str] = None,
        token: Optional[str] = None,
        timeout: int = 20,
        idle_reset_seconds: float = 25.0,
    ):
        self.project_id = project_id or getattr(settings, "SANITY_PROJECT_ID", "")
        self.dataset = dataset or getattr(settings, "SANITY_DATASET", "production")
        self.api_version = api_version or getattr(settings, "SANITY_API_VERSION", "2025-01-01")
        self.token = token if token is not None else getattr(settings, "SANITY_API_TOKEN", "")
        self.timeout = timeout
        self._idle_reset_seconds = idle_reset_seconds
        self._local = threading.local()

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        if self.token:
            session.headers.update({"Authorization": f"Bearer {self.token}"})
        session.headers.update({"Accept": "application/json"})
        return session

    def _reset_session(self) -> None:
        session: Optional[requests.Session] = getattr(self._local, "session", None)
        if session is not None:
            try:
                session.close()
            except Exception:
                pass
        self._local.session = None
        self._local.last_used = 0.0

    def _get_session(self) -> requests.Session:
        now = time.monotonic()
        session: Optional[requests.Session] = getattr(self._local, "session", None)
        last_used: float = getattr(self._local, "last_used", 0.0)
        if session is None or (now - last_used) >= self._idle_reset_seconds:
            if session is not None:
                try:
                    session.close()
                except Exception:
                    pass
            session = self._build_session()
            self._local.session = session
        self._local.last_used = now
        return session

    @property
    def _session(self) -> requests.Session:
        return self._get_session()

    def _request(
        self,
        method: str,
        url: str,
        *,
        max_retries: int = 2,
        retry_on_timeout: bool = False,
        **kwargs: Any,
    ) -> requests.Response:
        last_exc: Optional[Exception] = None
        for attempt in range(max_retries + 1):
            session = self._get_session()
            try:
                resp = session.request(method, url, **kwargs)
                self._local.last_used = time.monotonic()
                if (
                    resp.status_code in (502, 503, 504)
                    and retry_on_timeout
                    and attempt < max_retries
                ):
                    time.sleep(0.25 * (attempt + 1))
                    continue
                return resp
            except requests.exceptions.ConnectionError as exc:
                self._reset_session()
                last_exc = exc
                if attempt < max_retries:
                    time.sleep(0.25 * (attempt + 1))
                    continue
                raise
            except requests.exceptions.Timeout as exc:
                self._reset_session()
                last_exc = exc
                if retry_on_timeout and attempt < max_retries:
                    time.sleep(0.25 * (attempt + 1))
                    continue
                raise
        raise last_exc  # pragma: no cover

    @property
    def is_configured(self) -> bool:
        return bool(self.project_id and self.dataset and self.token)

    def _ensure_configured(self):
        if not self.project_id:
            raise SanityError("SANITY_PROJECT_ID belum dikonfigurasi di environment (.env).")
        if not self.dataset:
            raise SanityError("SANITY_DATASET belum dikonfigurasi di environment (.env).")

    def _base_url(self, use_cdn: bool = False) -> str:
        host = "apicdn.sanity.io" if use_cdn else "api.sanity.io"
        return f"https://{self.project_id}.{host}/v{self.api_version}"

    def query(
        self,
        groq: str,
        params: Optional[dict[str, Any]] = None,
        use_cdn: bool = False,
        perspective: str = "published",
    ) -> Any:
        self._ensure_configured()
        url = f"{self._base_url(use_cdn=use_cdn)}/data/query/{self.dataset}"
        query_params: dict[str, Any] = {
            "query": groq,
            "perspective": perspective,
        }
        if params:
            for key, value in params.items():
                param_key = key if key.startswith("$") else f"${key}"
                query_params[param_key] = json.dumps(value, ensure_ascii=False)

        try:
            # Gunakan POST jika query sangat panjang agar tidak kena batas URL length
            if len(groq) > 3500:
                payload = {"query": groq, "params": params or {}}
                resp = self._request(
                    "POST",
                    url,
                    max_retries=2,
                    retry_on_timeout=True,
                    params={"perspective": perspective},
                    json=payload,
                    timeout=self.timeout,
                )
            else:
                resp = self._request(
                    "GET",
                    url,
                    max_retries=2,
                    retry_on_timeout=True,
                    params=query_params,
                    timeout=self.timeout,
                )
        except requests.RequestException as exc:
            raise SanityError(f"Gagal terhubung ke Sanity API: {exc}") from exc

        if not resp.ok:
            raise SanityError(self._extract_error_message(resp), status_code=resp.status_code)

        data = resp.json()
        return _attach_template_ids(data.get("result"))

    def mutate(
        self,
        mutations: list[dict[str, Any]],
        visibility: str = "sync",
        return_ids: bool = False,
        return_documents: bool = False,
    ) -> dict[str, Any]:
        self._ensure_configured()
        if not self.token:
            raise SanityError("SANITY_API_TOKEN wajib diisi untuk operasi tulis (mutate).")
        if not mutations:
            return {"results": []}

        url = f"{self._base_url(use_cdn=False)}/data/mutate/{self.dataset}"
        params = {
            "visibility": visibility,
            "returnIds": "true" if return_ids else "false",
            "returnDocuments": "true" if return_documents else "false",
        }

        try:
            resp = self._request(
                "POST",
                url,
                max_retries=1,
                retry_on_timeout=False,
                params=params,
                json={"mutations": mutations},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise SanityError(f"Gagal menulis data ke Sanity API: {exc}") from exc

        if not resp.ok:
            raise SanityError(self._extract_error_message(resp), status_code=resp.status_code)

        return resp.json()

    def create(self, doc: dict[str, Any]) -> dict[str, Any]:
        return self.mutate([{"create": doc}], return_documents=True)

    def create_or_replace(self, doc: dict[str, Any]) -> dict[str, Any]:
        return self.mutate([{"createOrReplace": doc}], return_documents=True)

    def create_if_not_exists(self, doc: dict[str, Any]) -> dict[str, Any]:
        return self.mutate([{"createIfNotExists": doc}], return_documents=True)

    def patch(
        self,
        doc_id: str,
        set_fields: Optional[dict[str, Any]] = None,
        unset_fields: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        patch_body: dict[str, Any] = {"id": doc_id}
        if set_fields:
            patch_body["set"] = set_fields
        if unset_fields:
            patch_body["unset"] = unset_fields
        return self.mutate([{"patch": patch_body}], return_documents=True)

    def delete(self, doc_id: str) -> dict[str, Any]:
        return self.mutate([{"delete": {"id": doc_id}}])

    def upload_image_asset(
        self,
        file_bytes: bytes,
        filename: str = "dokumentasi.jpg",
        content_type: str = "image/jpeg",
    ) -> dict[str, str]:
        """
        Mengunggah file gambar langsung ke Sanity Assets API (aman untuk serverless Vercel).
        Mengembalikan {'asset_id': ..., 'asset_url': ...}.
        """
        self._ensure_configured()
        if not self.token:
            raise SanityError("SANITY_API_TOKEN wajib diisi untuk mengunggah foto dokumentasi.")
        if not file_bytes:
            raise SanityError("File gambar kosong.")

        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "-", (filename or "dokumentasi.jpg").strip())[:100]
        url = f"{self._base_url(use_cdn=False)}/assets/images/{self.dataset}"
        try:
            resp = self._request(
                "POST",
                url,
                max_retries=1,
                retry_on_timeout=False,
                params={"filename": safe_name},
                data=file_bytes,
                headers={"Content-Type": content_type or "image/jpeg"},
                timeout=max(self.timeout, 30),
            )
        except requests.RequestException as exc:
            raise SanityError(f"Gagal mengunggah gambar ke Sanity Assets: {exc}") from exc

        if not resp.ok:
            raise SanityError(self._extract_error_message(resp), status_code=resp.status_code)

        body = resp.json()
        doc = body.get("document") or {}
        asset_url = doc.get("url") or ""
        asset_id = doc.get("_id") or ""
        if not asset_url:
            raise SanityError("Sanity tidak mengembalikan URL aset gambar.")
        return {"asset_id": asset_id, "asset_url": asset_url}

    def ping(self) -> dict[str, Any]:
        """Verifikasi konektivitas & hitung dokumen per tipe di dataset."""
        counts = self.query(
            """{
                "pengguna": count(*[_type == "pengguna"]),
                "pengaturanSistem": count(*[_type == "pengaturanSistem"]),
                "masterWilayah": count(*[_type == "masterWilayah"]),
                "kategoriBencana": count(*[_type == "kategoriBencana"]),
                "siklusLaporan": count(*[_type == "siklusLaporan"]),
                "kejadianBencana": count(*[_type == "kejadianBencana"]),
                "beritaBencana": count(*[_type == "beritaBencana"]),
                "logAuditVerifikasi": count(*[_type == "logAuditVerifikasi"]),
                "laporanHarian": count(*[_type == "laporanHarian"])
            }"""
        )
        return {
            "project_id": self.project_id,
            "dataset": self.dataset,
            "counts": counts or {},
        }

    @staticmethod
    def _extract_error_message(resp: requests.Response) -> str:
        try:
            body = resp.json()
            err = body.get("error")
            if isinstance(err, dict):
                return err.get("description") or err.get("message") or str(err)
            if err:
                return str(err)
            return body.get("message") or f"HTTP {resp.status_code}"
        except Exception:
            return f"Sanity API error HTTP {resp.status_code}: {resp.text[:250]}"


_client_instance: Optional[SanityClient] = None


def get_sanity_client() -> SanityClient:
    global _client_instance
    if _client_instance is None:
        _client_instance = SanityClient()
    return _client_instance
