from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ..core.config import settings

try:
    import httpx  # type: ignore
except Exception:
    httpx = None


# Explicit honest integration states
STATUS_SUCCESS = "SUCCESS"
STATUS_MISMATCH = "MISMATCH"
STATUS_NOT_FOUND = "NOT_FOUND"
STATUS_PENDING = "PENDING"
STATUS_FAILED = "FAILED"
STATUS_UNAVAILABLE = "UNAVAILABLE"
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

    def verify(
        self,
        *,
        document_type: str | None = None,
        document_number: str | None = None,
        name: str | None = None,
        dob: str | None = None,
        consent_token: str | None = None,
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
                status=STATUS_PENDING,
                verified=False,
                reference=None,
                message=(
                    "Applicant DigiLocker OAuth2/PKCE consent token is required before querying issued documents."
                ),
                data={"document_type": document_type, "requires_oauth_consent": True},
            )

        if httpx is None:
            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_UNAVAILABLE,
                verified=False,
                message="HTTP client library (httpx) is not installed.",
            )

        start = time.monotonic()
        try:
            url = f"{settings.digilocker_api_base.rstrip('/')}/verify/document"
            with httpx.Client(timeout=10.0) as client:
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
                    STATUS_SUCCESS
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

            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_FAILED,
                verified=False,
                latency_ms=elapsed,
                response_code=resp.status_code,
                message=f"DigiLocker endpoint returned HTTP {resp.status_code}.",
            )
        except Exception as exc:
            elapsed = int((time.monotonic() - start) * 1000)
            return AuthorizedSourceResult(
                provider=self.provider_name,
                status=STATUS_UNAVAILABLE,
                verified=False,
                latency_ms=elapsed,
                message=f"DigiLocker service unreachable: {type(exc).__name__}.",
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
