from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from ..core.config import settings

try:
    import httpx  # type: ignore
except Exception:
    httpx = None


# Explicit honest integration states (strictly distinguishing unavailable vs negative finding)
STATUS_VERIFIED = "VERIFIED"
STATUS_SUCCESS = "VERIFIED"  # Backwards-compatible alias for verified response
STATUS_MISMATCH = "MISMATCH"
STATUS_NOT_FOUND = "NOT_FOUND"
STATUS_VERIFICATION_IN_PROGRESS = "VERIFICATION_IN_PROGRESS"
STATUS_PENDING = STATUS_VERIFICATION_IN_PROGRESS  # Backwards-compatible alias
STATUS_CONNECTION_FAILED = "CONNECTION_FAILED"
STATUS_FAILED = "FAILED"
STATUS_SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
STATUS_UNAVAILABLE = STATUS_SOURCE_UNAVAILABLE  # Backwards-compatible alias
STATUS_NOT_CONFIGURED = "NOT_CONFIGURED"


@dataclass
class AuthorizedSourceResult:
    provider: str
    status: str
    verified: bool
    reference: str | None = None
    message: str | None = None
    latency_ms: int | None = None
    response_code: int | None = None
    data: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "status": self.status,
            "verified": self.verified,
            "reference": self.reference,
            "message": self.message,
            "latency_ms": self.latency_ms,
            "response_code": self.response_code,
            "data": self.data or {},
        }


class SourceAdapter(ABC):
    provider_name: str
    supported_documents: set[str]

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def setup_requirements(self) -> list[str]:
        ...

    @abstractmethod
    def verify(
        self,
        *,
        document_type: str | None = None,
        document_number: str | None = None,
        name: str | None = None,
        dob: str | None = None,
        consent_token: str | None = None,
    ) -> AuthorizedSourceResult:
        ...


class DigiLockerAdapter(SourceAdapter):
    """
    Authorized DigiLocker integration adapter.

    TRUTHFULNESS CONTRACT:
    Never returns SUCCESS / verified=True unless an actual authenticated HTTP
    response from the configured DigiLocker endpoint has been received.
    """

    provider_name = "DigiLocker"
    supported_documents = {"Aadhaar Card", "PAN Card", "Driver’s License", "Driver's License", "Passport"}

    def is_configured(self) -> bool:
        return settings.digilocker_configured

    def setup_requirements(self) -> list[str]:
        missing = []
        if not settings.digilocker_client_id:
            missing.append("DIGILOCKER_CLIENT_ID")
        if not settings.digilocker_client_secret:
            missing.append("DIGILOCKER_CLIENT_SECRET")
        if not settings.digilocker_api_base:
            missing.append("DIGILOCKER_API_BASE")
        return missing

    def build_oauth_authorize_url(
        self,
        *,
        state: str,
        code_challenge: str,
        scope: str = "openid",
    ) -> str | None:
        """Build official DigiLocker OAuth2/PKCE authorization URL when configured."""
        if not (settings.digilocker_client_id and settings.digilocker_api_base and settings.digilocker_redirect_uri):
            return None
        params = urlencode({
            "response_type": "code",
            "client_id": settings.digilocker_client_id,
            "redirect_uri": settings.digilocker_redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "scope": scope,
        })
        return f"{settings.digilocker_api_base.rstrip('/')}/public/oauth2/1/authorize?{params}"

    def exchange_code_for_token(
        self,
        *,
        code: str,
        code_verifier: str,
        timeout_seconds: float = 10.0,
    ) -> dict[str, Any]:
        """Exchange OAuth2 authorization code for an access token (never logs secrets)."""
        if not self.is_configured() or not settings.digilocker_redirect_uri:
            return {"status": STATUS_NOT_CONFIGURED, "access_token": None, "message": "DigiLocker OAuth2 credentials are incomplete."}
        if httpx is None:
            return {"status": STATUS_SOURCE_UNAVAILABLE, "access_token": None, "message": "HTTP client library (httpx) is not installed."}
        token_url = f"{settings.digilocker_api_base.rstrip('/')}/public/oauth2/1/token"
        try:
            with httpx.Client(timeout=timeout_seconds) as client:
                resp = client.post(
                    token_url,
                    data={
                        "grant_type": "authorization_code",
                        "code": code,
                        "client_id": settings.digilocker_client_id,
                        "client_secret": settings.digilocker_client_secret,
                        "redirect_uri": settings.digilocker_redirect_uri,
                        "code_verifier": code_verifier,
                    },
                )
            if resp.status_code == 200:
                payload = resp.json()
                tok = payload.get("access_token")
                if tok:
                    return {
                        "status": STATUS_VERIFIED,
                        "access_token": tok,
                        "expires_in": payload.get("expires_in"),
                        "token_type": payload.get("token_type", "Bearer"),
                    }
            return {
                "status": STATUS_FAILED,
                "access_token": None,
                "response_code": resp.status_code,
                "message": f"DigiLocker token endpoint returned HTTP {resp.status_code}.",
            }
        except (httpx.TimeoutException, httpx.ConnectError, httpx.RequestError) as exc:
            return {
                "status": STATUS_CONNECTION_FAILED,
                "access_token": None,
                "message": f"DigiLocker token exchange connection failed: {type(exc).__name__}.",
            }

    def verify(
        self,
        *,
        document_type: str | None = None,
        document_number: str | None = None,
        name: str | None = None,
        dob: str | None = None,
        consent_token: str | None = None,
        timeout_seconds: float = 10.0,
    ) -> AuthorizedSourceResult:
        if not self.is_configured():
            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_NOT_CONFIGURED,
                verified=False,
                reference=None,
                message=(
                    "DigiLocker API credentials are not configured. "
                    "No government-source verification was performed."
                ),
                data={
                    "missing_env": self.setup_requirements(),
                    "document_type": document_type,
                    "document_number_provided": bool(document_number),
                },
            )

        if not consent_token:
            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_VERIFICATION_IN_PROGRESS,
                verified=False,
                reference=None,
                message=(
                    "Awaiting applicant DigiLocker OAuth2/PKCE consent token before querying issued documents."
                ),
                data={"document_type": document_type, "requires_oauth_consent": True},
            )

        if httpx is None:
            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_SOURCE_UNAVAILABLE,
                verified=False,
                message="HTTP client library (httpx) is not installed.",
            )

        start = time.monotonic()
        try:
            url = f"{settings.digilocker_api_base.rstrip('/')}/verify/document"
            with httpx.Client(timeout=timeout_seconds) as client:
                resp = client.post(
                    url,
                    headers={"Authorization": f"Bearer {consent_token}"},
                    json={
                        "document_type": document_type,
                        "document_number": document_number,
                        "name": name,
                        "dob": dob,
                    },
                )
            elapsed = int((time.monotonic() - start) * 1000)

            if resp.status_code == 200:
                body = resp.json()
                is_verified = bool(body.get("verified") is True and body.get("reference_id"))
                status = (
                    STATUS_VERIFIED
                    if is_verified
                    else STATUS_MISMATCH
                    if body.get("mismatch")
                    else STATUS_NOT_FOUND
                )
                return AuthorizedSourceResult(
                    provider=self.provider_name,
                    status=status,
                    verified=is_verified,
                    reference=body.get("reference_id"),
                    message=body.get("message") or f"Authenticated DigiLocker response received ({status}).",
                    latency_ms=elapsed,
                    response_code=resp.status_code,
                    data={"issuer": body.get("issuer"), "document_type": document_type},
                )

            if resp.status_code == 404:
                return AuthorizedSourceResult(
                    provider=self.provider_name,
                    status=STATUS_NOT_FOUND,
                    verified=False,
                    latency_ms=elapsed,
                    response_code=404,
                    message="Document not found in applicant's DigiLocker issued documents.",
                )

            if resp.status_code in {429, 502, 503, 504} or resp.status_code >= 500:
                return AuthorizedSourceResult(
                    provider=self.provider_name,
                    status=STATUS_SOURCE_UNAVAILABLE,
                    verified=False,
                    latency_ms=elapsed,
                    response_code=resp.status_code,
                    message=f"DigiLocker source temporarily unavailable (HTTP {resp.status_code}).",
                )

            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_FAILED,
                verified=False,
                latency_ms=elapsed,
                response_code=resp.status_code,
                message=f"DigiLocker endpoint rejected request (HTTP {resp.status_code}).",
            )
        except (httpx.TimeoutException, httpx.ConnectError, httpx.RequestError) as exc:
            elapsed = int((time.monotonic() - start) * 1000)
            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_CONNECTION_FAILED,
                verified=False,
                latency_ms=elapsed,
                message=f"DigiLocker connection failed: {type(exc).__name__}.",
            )
        except Exception as exc:
            elapsed = int((time.monotonic() - start) * 1000)
            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_SOURCE_UNAVAILABLE,
                verified=False,
                latency_ms=elapsed,
                message=f"DigiLocker verification unavailable: {type(exc).__name__}.",
            )


class PlannedRegistryAdapter(SourceAdapter):
    """Explicit placeholder adapter for government registries pending agency authorization."""

    def __init__(self, provider_name: str, supported_documents: set[str], note: str) -> None:
        self.provider_name = provider_name
        self.supported_documents = supported_documents
        self._note = note

    def is_configured(self) -> bool:
        return False

    def setup_requirements(self) -> list[str]:
        return [f"Formal agency onboarding / API authorization for {self.provider_name}"]

    def verify(self, **kwargs) -> AuthorizedSourceResult:
        return AuthorizedSourceResult(
            provider=self.provider_name,
            status=STATUS_NOT_CONFIGURED,
            verified=False,
            message=self._note,
            data={"planned": True},
        )


class AuthorizedSourceService:
    def __init__(self) -> None:
        self.adapters: list[SourceAdapter] = [
            DigiLockerAdapter(),
            PlannedRegistryAdapter(
                "NSDL / Income Tax PAN API",
                {"PAN Card"},
                "Planned integration — requires authorized Protean/NSDL API credentials. No live lookup performed.",
            ),
            PlannedRegistryAdapter(
                "Parivahan / Sarathi DL Registry",
                {"Driver’s License", "Driver's License"},
                "Planned integration — requires authorized MoRTH/NIC API gateway access. No live lookup performed.",
            ),
            PlannedRegistryAdapter(
                "Election Commission EPIC Portal",
                {"Voter ID"},
                "Planned integration — requires authorized ECI verification API access. No live lookup performed.",
            ),
        ]

    def integration_statuses(self) -> list[dict[str, Any]]:
        out = []
        for a in self.adapters:
            configured = a.is_configured()
            out.append({
                "provider": a.provider_name,
                "configured": configured,
                "status": "CONFIGURED_READY" if configured else ("PLANNED" if isinstance(a, PlannedRegistryAdapter) else STATUS_NOT_CONFIGURED),
                "supported_documents": sorted(a.supported_documents),
                "setup_requirements": a.setup_requirements(),
            })
        return out

    def verify_document(
        self,
        *,
        document_type: str | None = None,
        document_number: str | None = None,
        name: str | None = None,
        dob: str | None = None,
        consent_token: str | None = None,
    ) -> dict[str, Any]:
        # Default primary adapter is DigiLocker; report truthful status
        primary = self.adapters[0]
        result = primary.verify(
            document_type=document_type,
            document_number=document_number,
            name=name,
            dob=dob,
            consent_token=consent_token,
        )
        return result.as_dict()


authorized_source_service = AuthorizedSourceService()
