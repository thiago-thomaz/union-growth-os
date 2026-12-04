import hashlib
import hmac
import html
import re
import secrets
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

bearer_scheme = HTTPBearer(auto_error=False)
_fernet = Fernet(settings.fernet_key)

# In-memory bounded sliding window rate limiter
_RATE_LOCK = threading.Lock()
_rate_buckets: dict[str, list[float]] = defaultdict(list)
_MAX_RATE_TRACKED_KEYS = 5000

_INVALIDATED_PASSWORD_SHA256 = {
    # Legacy weak/exposed default credentials stored strictly as SHA-256 digests (zero plaintext in source)
    "f6b5053348a8a4a00989623c0431df20302e2f9df19fd589140493ab11c8ac9b",
    "2b343aeea14549aa8059941bd4214de842c54575bbacc869636e3f4e73580492",
}

INVALIDATED_WEAK_PASSWORDS = {
    "admin123",
    "admin123456",
    "1234567890",
    "password123",
    "qwerty1234",
}


def is_invalidated_password_candidate(password: str) -> bool:
    """Checks both exact weak defaults and compromised historical passwords via SHA-256 digest."""
    raw = (password or "").strip()
    if not raw:
        return True
    if raw.lower() in INVALIDATED_WEAK_PASSWORDS:
        return True
    digest_exact = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    digest_lower = hashlib.sha256(raw.lower().encode("utf-8")).hexdigest()
    return digest_exact in _INVALIDATED_PASSWORD_SHA256 or digest_lower in _INVALIDATED_PASSWORD_SHA256


def validate_strong_password(password: str) -> tuple[bool, str]:
    """
    Validates that a password meets enterprise security requirements and is NOT
    an invalidated default or previously exposed credential.
    """
    if not password or len(password) < 10:
        return False, "A senha deve ter no mínimo 10 caracteres."
    if is_invalidated_password_candidate(password):
        return False, "Esta senha padrão/comprometida foi invalidada por política de segurança. Escolha uma senha forte exclusiva."
    if not re.search(r"[A-Z]", password):
        return False, "A senha deve conter pelo menos uma letra maiúscula."
    if not re.search(r"[a-z]", password):
        return False, "A senha deve conter pelo menos uma letra minúscula."
    if not re.search(r"\d", password):
        return False, "A senha deve conter pelo menos um número."
    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "A senha deve conter pelo menos um caractere especial (ex: !@#$%&*)."
    return True, "Senha forte validada."


def hash_password(password: str) -> str:
    pwd_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8")[:72],
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token inválido ou expirado: {exc}",
        )


def encrypt_secret(plain_text: str) -> str:
    if not plain_text:
        return ""
    return _fernet.encrypt(plain_text.encode("utf-8")).decode("utf-8")


def decrypt_secret(cipher_text: str) -> str:
    if not cipher_text:
        return ""
    try:
        return _fernet.decrypt(cipher_text.encode("utf-8")).decode("utf-8")
    except Exception:
        return ""


def mask_secret(plain_text: str) -> str:
    if not plain_text:
        return ""
    if len(plain_text) <= 6:
        return "***"
    return f"{plain_text[:3]}...{plain_text[-3:]}"


def sanitize_text(value: str | None) -> str:
    if not value:
        return ""
    cleaned = str(value).strip()
    # Unescape any previously double-escaped entities first before stripping unsafe HTML
    for _ in range(2):
        cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"<script.*?>.*?</script>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"javascript:", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"on\w+\s*=", "", cleaned, flags=re.IGNORECASE)
    # Neutralize raw HTML angle brackets without turning '&' into '&amp;' (React escapes JSX text natively)
    return cleaned.replace("<", "&lt;").replace(">", "&gt;").strip()


def decode_legacy_html_entities(value: str | None) -> str:
    """Normalizes legacy double-escaped HTML entities (&amp;amp; -> &) while keeping angle brackets safe."""
    if not value:
        return ""
    out = str(value)
    for _ in range(3):
        out = out.replace("&amp;", "&").replace("&#x27;", "'").replace("&quot;", '"')
    return out


def generate_high_impact_token(user_id: int, tenant_id: int, action_type: str) -> str:
    """Generate a deterministic HMAC confirmation token for high-impact actions."""
    minute_bucket = int(time.time() // 600)
    msg = f"{user_id}:{tenant_id}:{action_type}:{minute_bucket}".encode("utf-8")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:16]
    return f"CONFIRM-{sig.upper()}"


def verify_high_impact_token(user_id: int, tenant_id: int, action_type: str, token: str) -> bool:
    if not token:
        return False
    for offset in (0, -1):
        minute_bucket = int(time.time() // 600) + offset
        msg = f"{user_id}:{tenant_id}:{action_type}:{minute_bucket}".encode("utf-8")
        sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:16]
        if hmac.compare_digest(token, f"CONFIRM-{sig.upper()}"):
            return True
    return False


_login_failures: dict[str, list[float]] = defaultdict(list)
LOGIN_MAX_FAILURES = 8
LOGIN_WINDOW_SECONDS = 300


def _login_key(request: Request, email: str) -> str:
    ip = request.client.host if request.client else "local"
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return f"{fwd or ip}|{email.lower()}"


def _prune_stale_ip_buckets(now: float) -> None:
    """Evicta chaves expiradas dos dicionários em memória para prevenir exaustão por flood de IPs."""
    cutoff_rate = now - 60.0
    for k in list(_rate_buckets.keys()):
        fresh = [t for t in _rate_buckets[k] if t > cutoff_rate]
        if fresh:
            _rate_buckets[k] = fresh
        else:
            _rate_buckets.pop(k, None)
    cutoff_login = now - LOGIN_WINDOW_SECONDS
    for k in list(_login_failures.keys()):
        fresh_l = [t for t in _login_failures[k] if t > cutoff_login]
        if fresh_l:
            _login_failures[k] = fresh_l
        else:
            _login_failures.pop(k, None)


def check_login_allowed(request: Request, email: str) -> None:
    key = _login_key(request, email)
    now = time.time()
    with _RATE_LOCK:
        if len(_login_failures) > _MAX_RATE_TRACKED_KEYS:
            _prune_stale_ip_buckets(now)
        _login_failures[key] = [t for t in _login_failures[key] if t > now - LOGIN_WINDOW_SECONDS]
        if not _login_failures[key]:
            _login_failures.pop(key, None)
            return
        if len(_login_failures[key]) >= LOGIN_MAX_FAILURES:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Muitas tentativas de login falhas. Aguarde alguns minutos.",
            )


def register_login_failure(request: Request, email: str) -> None:
    with _RATE_LOCK:
        _login_failures[_login_key(request, email)].append(time.time())


def clear_login_failures(request: Request, email: str) -> None:
    with _RATE_LOCK:
        _login_failures.pop(_login_key(request, email), None)


def enforce_rate_limit(request: Request) -> None:
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    client_ip = (fwd or (request.client.host if request.client else "local"))[:64]
    now = time.time()
    window_start = now - 60.0
    with _RATE_LOCK:
        if len(_rate_buckets) > _MAX_RATE_TRACKED_KEYS:
            _prune_stale_ip_buckets(now)
        bucket = [t for t in _rate_buckets.get(client_ip, []) if t > window_start]
        if len(bucket) >= settings.RATE_LIMIT_PER_MINUTE:
            _rate_buckets[client_ip] = bucket
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Limite de requisições excedido (Rate Limit). Aguarde alguns segundos.",
            )
        bucket.append(now)
        _rate_buckets[client_ip] = bucket


def get_user_token_version(user) -> int:
    import json as _json

    try:
        return int(_json.loads(user.preferences_json or "{}").get("token_version", 1) or 1)
    except Exception:
        return 1


def bump_user_token_version(user) -> int:
    import json as _json

    try:
        prefs = _json.loads(user.preferences_json or "{}")
    except Exception:
        prefs = {}
    new_ver = int(prefs.get("token_version", 1) or 1) + 1
    prefs["token_version"] = new_ver
    prefs["sessions_revoked_at"] = datetime.now(timezone.utc).isoformat()
    user.preferences_json = _json.dumps(prefs, ensure_ascii=False)
    return new_ver


def user_must_change_password(user) -> bool:
    import json as _json

    try:
        return bool(_json.loads(user.preferences_json or "{}").get("must_change_password"))
    except Exception:
        return False


def user_requires_blocking_password_change(user) -> bool:
    import json as _json

    try:
        prefs = _json.loads(user.preferences_json or "{}")
        return bool(prefs.get("must_change_password")) and bool(prefs.get("enforce_password_change_block", True))
    except Exception:
        return False


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
):
    from app.models.entities import User

    enforce_rate_limit(request)
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária. Forneça Bearer Token no cabeçalho Authorization (tokens em URL são proibidos).",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token sem identificador de usuário.")
    user = db.query(User).filter(User.id == int(user_id), User.is_active == True).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário não encontrado ou inativo.")

    token_ver = int(payload.get("tv", 1) or 1)
    if token_ver != get_user_token_version(user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão revogada após alteração de senha ou encerramento global. Faça login novamente.",
        )

    if user_requires_blocking_password_change(user) and request.url.path not in ("/api/v1/auth/change-password", "/api/v1/auth/me"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="PASSWORD_CHANGE_REQUIRED: defina uma nova senha forte em /api/v1/auth/change-password antes de continuar.",
        )

    header_tenant = request.headers.get("X-Tenant-Id")
    if header_tenant is not None and str(header_tenant).strip() != "":
        if not str(header_tenant).strip().isdigit():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="X-Tenant-Id inválido (Isolamento Multi-Tenant).",
            )
        requested_tid = int(str(header_tenant).strip())
        if requested_tid != user.tenant_id:
            if user.role != "owner":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Acesso negado ao Tenant solicitado (Isolamento Multi-Tenant).",
                )
            from app.models.entities import Tenant
            t = db.query(Tenant).filter(Tenant.id == requested_tid, Tenant.owner_email == user.email).first()
            if not t:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Acesso negado ao Tenant solicitado: organização não pertence ao usuário autenticado.",
                )
            user.active_tenant_override = requested_tid
    return user


def get_active_tenant_id(user) -> int:
    return getattr(user, "active_tenant_override", None) or user.tenant_id


def require_roles(*allowed_roles: str):
    def _checker(user=Depends(get_current_user)):
        if user.role not in allowed_roles and user.role != "owner":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permissão insuficiente. Requer um dos papéis: {', '.join(allowed_roles)}",
            )
        return user

    return _checker


def validate_public_http_url(raw_url: str) -> str:
    """
    Valida URL para prevenção estrita de SSRF:
    - Permite somente esquemas http:// ou https:// (sem credenciais embutidas).
    - Bloqueia localhost, .local, .internal, IPs privados (RFC1918), loopback (127.0.0.0/8, ::1),
      link-local / metadados cloud (169.254.0.0/16), multicast e IPs reservados.
    """
    import ipaddress
    import socket
    import urllib.parse

    url = (raw_url or "").strip()
    if not url:
        raise ValueError("URL não pode estar vazia.")
    if "://" not in url:
        url = f"https://{url}"

    parsed = urllib.parse.urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ValueError(f"Esquema de URL não permitido pela política de segurança SSRF: '{scheme}'.")
    if parsed.username or parsed.password:
        raise ValueError("Credenciais embutidas na URL são proibidas por segurança.")

    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("Hostname inválido na URL fornecida.")

    blocked_hosts = {"localhost", "localhost.localdomain", "metadata", "metadata.google.internal"}
    if host in blocked_hosts or host.endswith(".local") or host.endswith(".internal") or host.endswith(".localhost"):
        raise ValueError(f"Destino interno ou restrito bloqueado (SSRF): '{host}'.")

    def _check_ip(ip_str: str) -> None:
        addr = ipaddress.ip_address(ip_str)
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast or addr.is_reserved or addr.is_unspecified:
            raise ValueError(f"Endereço IP privado/interno/loopback/metadados bloqueado por política anti-SSRF: '{ip_str}'.")

    try:
        _check_ip(host)
    except ValueError as ve:
        if "bloqueado por política" in str(ve):
            raise
        # Host não é IP literal -> resolver DNS quando online e validar todos os registros retornados
        try:
            infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
            for info in infos:
                ip_val = info[4][0].split("%")[0]
                _check_ip(ip_val)
        except socket.gaierror:
            # Domínio público pode falhar DNS em ambientes isolados/offline -> tratado como fallback HTTP no caller
            pass

    return url


def safe_public_http_get(
    raw_url: str,
    timeout: float = 7.0,
    headers: dict[str, str] | None = None,
    max_redirects: int = 3,
):
    """Executa HTTP GET validando URL inicial e todo destino de redirect contra SSRF."""
    import urllib.parse
    import httpx

    current_url = validate_public_http_url(raw_url)
    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        for _ in range(max_redirects + 1):
            resp = client.get(current_url, headers=headers)
            if resp.status_code in (301, 302, 303, 307, 308):
                loc = (resp.headers.get("location") or "").strip()
                if not loc:
                    return resp
                next_url = urllib.parse.urljoin(current_url, loc)
                current_url = validate_public_http_url(next_url)
                continue
            return resp
    raise ValueError("Limite de redirecionamentos HTTP excedido.")


