"""Quién es cada uno, según Cloudflare Access.

Con el servidor detrás de Access, cada pedido trae un JWT firmado por Cloudflare (cabecera
`Cf-Access-Jwt-Assertion` o cookie `CF_Authorization`) con el mail que verificó. Acá se comprueba la
firma con las claves públicas del equipo y que sea de esta aplicación (AUD): nadie puede hacerse
pasar por otro, ni siquiera desde la red de casa. Es lo mismo que hace el truco.
"""

from __future__ import annotations

from typing import Any

import jwt
from fastapi import Request


class AccesoCloudflare:
    def __init__(self, equipo: str, aud: str, clave_publica: Any = None):
        self.emisor = f"https://{equipo}.cloudflareaccess.com"
        self.aud = aud
        self._clave = clave_publica  # para las pruebas; si no, las del equipo
        self._jwks = None if clave_publica is not None else jwt.PyJWKClient(f"{self.emisor}/cdn-cgi/access/certs")

    def email(self, request: Request) -> str | None:
        """El mail verificado por Cloudflare, o None si el pedido no trae un JWT válido."""
        token = request.headers.get("cf-access-jwt-assertion") or request.cookies.get("CF_Authorization")
        if not token:
            return None
        try:
            clave = self._clave if self._jwks is None else self._jwks.get_signing_key_from_jwt(token).key
            datos = jwt.decode(token, clave, algorithms=["RS256"], audience=self.aud, issuer=self.emisor)
        except (jwt.PyJWTError, OSError):
            return None
        email = datos.get("email")
        return str(email).strip().lower() if email else None
