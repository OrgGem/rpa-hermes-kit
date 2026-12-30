"""OpenAPI 3.x / Swagger 2.0 document -> UTCP manual."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from .manual import METHODS, UtcpError

_BODY_TYPES = ("application/json", "application/x-www-form-urlencoded", "text/plain")
_DROPPED_KEYS = frozenset({"xml", "externalDocs", "discriminator", "example", "nullable", "$schema", "$id"})
_CLIENT_HEADERS = frozenset({"authorization", "content-type", "accept"})
_MAX_NODES = 3000  # per operation: schemas that refer to each other can expand without end
_MAX_DESCRIPTION = 1000


def is_openapi(data: Any) -> bool:
    return isinstance(data, dict) and ("openapi" in data or "swagger" in data) and isinstance(data.get("paths"), dict)


def _python_regex(pattern: Any) -> bool:
    try:
        re.compile(pattern)
    except (re.error, TypeError):
        return False
    return True


class Converter:
    """One conversion. ``skipped`` lists what could not be turned into a tool, and why."""

    def __init__(self, spec: dict[str, Any], *, source_url: str = "", base_url: str = "") -> None:
        self.spec = spec
        self.skipped: list[str] = []
        self.base_url = (base_url or self._server(source_url)).rstrip("/")
        if not urlsplit(self.base_url).netloc:
            raise UtcpError("the document does not say where the API lives; pass --base-url https://...")
        components = spec.get("components") or {}
        self.schemes = components.get("securitySchemes") or spec.get("securityDefinitions") or {}
        self._nodes = 0

    def convert(self) -> dict[str, Any]:
        tools, names = [], set()
        for path, item in self.spec["paths"].items():
            item = self._resolve(item)
            for method in METHODS:
                operation = item.get(method.lower())
                if not isinstance(operation, dict):
                    continue
                name = str(operation.get("operationId") or f"{method.lower()}_{path.strip('/')}")
                name = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or method.lower()
                while name in names:
                    name += "_2"
                try:
                    tools.append(self._tool(name, method, path, item, operation))
                    names.add(name)
                except UtcpError as exc:
                    self.skipped.append(f"{method} {path}: {exc}")
        info = self.spec.get("info") or {}
        return {"utcp_version": "1.0.1", "manual_version": str(info.get("version") or "1.0.0"), "tools": tools}

    # --- document parts -------------------------------------------------------------------

    def _server(self, source_url: str) -> str:
        if "swagger" in self.spec:
            host = self.spec.get("host") or urlsplit(source_url).netloc
            schemes = self.spec.get("schemes") or [urlsplit(source_url).scheme or "https"]
            scheme = "https" if "https" in schemes else schemes[0]
            return f"{scheme}://{host}{self.spec.get('basePath') or ''}" if host else ""
        server = next(iter(self.spec.get("servers") or []), {})
        url = str(server.get("url") or "/")
        for name, variable in (server.get("variables") or {}).items():
            url = url.replace("{" + name + "}", str(variable.get("default", "")))
        return urljoin(source_url, url) if source_url else url

    def _resolve(self, node: Any) -> Any:
        """*node*, or what its local ``$ref`` points to."""
        seen = set()
        while isinstance(node, dict) and isinstance(ref := node.get("$ref"), str):
            if ref in seen or not ref.startswith("#/"):
                return {}
            seen.add(ref)
            node = self.spec
            for part in ref[2:].split("/"):
                node = node.get(unquote(part).replace("~1", "/").replace("~0", "~")) if isinstance(node, dict) else None
        return node if node is not None else {}

    def _schema(self, node: Any, stack: tuple[str, ...] = ()) -> Any:
        """A self-contained copy of a schema: the model never sees the rest of the document."""
        if isinstance(node, list):
            return [self._schema(item, stack) for item in node]
        if not isinstance(node, dict):
            return node
        self._nodes += 1
        ref = node.get("$ref")
        if isinstance(ref, str):
            if ref in stack or self._nodes > _MAX_NODES:
                return {"type": "object", "description": f"Nested {ref.rsplit('/', 1)[-1]}"}
            siblings = {key: value for key, value in node.items() if key != "$ref"}
            return self._schema({**self._resolve(node), **siblings}, (*stack, ref))
        out: dict[str, Any] = {}
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                # Read-only properties are the server's to fill in.
                out[key] = {name: self._schema(item, stack) for name, item in value.items()
                            if not (isinstance(item, dict) and self._resolve(item).get("readOnly"))}
            elif key in ("enum", "const", "default", "examples"):
                out[key] = value
            elif key == "pattern" and not _python_regex(value):
                continue  # JavaScript-only syntax would break the argument check
            elif key in ("exclusiveMinimum", "exclusiveMaximum") and isinstance(value, bool):
                continue  # OpenAPI 3.0 spelling, not valid JSON Schema
            elif key not in _DROPPED_KEYS and not key.startswith("x-"):
                out[key] = self._schema(value, stack)
        if isinstance(out.get("required"), list) and isinstance(out.get("properties"), dict):
            out["required"] = [name for name in out["required"] if name in out["properties"]]
        if "example" in node:
            out["examples"] = [node["example"]]
        if node.get("nullable") is True and isinstance(out.get("type"), str):
            out["type"] = [out["type"], "null"]
            if isinstance(out.get("enum"), list) and None not in out["enum"]:
                out["enum"] = [*out["enum"], None]
        return out

    # --- one operation --------------------------------------------------------------------

    def _tool(self, name: str, method: str, path: str, item: dict, operation: dict) -> dict[str, Any]:
        self._nodes = 0
        parameters: dict[tuple[str, str], dict] = {}
        for raw in [*(item.get("parameters") or []), *(operation.get("parameters") or [])]:
            parameter = self._resolve(raw)
            parameters[(str(parameter.get("name")), str(parameter.get("in")))] = parameter
        properties: dict[str, Any] = {}
        required: list[str] = []
        header_fields: list[str] = []
        body = self._request_body(operation, parameters)
        for (label, place), parameter in parameters.items():
            if place not in ("path", "query", "header") or label.lower() in _CLIENT_HEADERS:
                if place == "cookie" and parameter.get("required"):
                    raise UtcpError(f"needs the cookie {label}")
                continue
            properties[label] = self._parameter_schema(parameter)
            if parameter.get("required") or place == "path":
                required.append(label)
            if place == "header":
                header_fields.append(label)
        call: dict[str, Any] = {
            "call_template_type": "http", "http_method": method, "url": self.base_url + "/" + path.lstrip("/")}
        if body:
            body_field = "body" if "body" not in properties else "request_body"
            schema, body_required, content_type = body
            properties[body_field] = schema
            if body_required:
                required.append(body_field)
            call |= {"content_type": content_type, "body_field": body_field}
        if header_fields:
            call["header_fields"] = header_fields
        call |= self._security(operation)
        inputs: dict[str, Any] = {"type": "object", "properties": properties}
        if required:
            inputs["required"] = list(dict.fromkeys(required))
        return {"name": name, "description": self._description(method, path, operation), "inputs": inputs,
                "tags": [str(tag) for tag in operation.get("tags") or []], "tool_call_template": call}

    @staticmethod
    def _description(method: str, path: str, operation: dict) -> str:
        parts = [str(operation.get(key) or "").strip() for key in ("summary", "description")]
        text = "\n".join(dict.fromkeys(part for part in parts if part)) or f"{method} {path}"
        if operation.get("deprecated"):
            text = f"(Deprecated) {text}"
        return text if len(text) <= _MAX_DESCRIPTION else text[:_MAX_DESCRIPTION].rstrip() + "…"

    def _parameter_schema(self, parameter: dict) -> dict[str, Any]:
        schema = parameter.get("schema")
        if schema is None and parameter.get("content"):
            schema = next(iter(parameter["content"].values()), {}).get("schema")
        if schema is None:  # Swagger 2.0 keeps the schema keys on the parameter itself
            schema = {key: parameter[key] for key in ("type", "items", "enum", "default", "format", "minimum",
                                                      "maximum", "pattern") if key in parameter}
        out = self._schema(schema)
        if parameter.get("description"):
            out["description"] = str(parameter["description"])
        return out

    def _request_body(self, operation: dict, parameters: dict) -> tuple[dict, bool, str] | None:
        if "swagger" in self.spec:
            return self._swagger_body(operation, parameters)
        body = self._resolve(operation.get("requestBody"))
        content = body.get("content") or {} if isinstance(body, dict) else {}
        if not content:
            return None
        for wanted in _BODY_TYPES:
            for declared, media in content.items():
                kind = declared.split(";")[0].strip().lower()
                if kind == wanted or (wanted == "application/json" and kind.endswith("+json")):
                    schema = self._schema(media.get("schema") or {})
                    if body.get("description"):
                        schema.setdefault("description", str(body["description"]))
                    return schema, bool(body.get("required")), kind
        raise UtcpError(f"request body type {', '.join(content)} is not supported")

    def _swagger_body(self, operation: dict, parameters: dict) -> tuple[dict, bool, str] | None:
        for (_, place), parameter in parameters.items():
            if place == "body":
                return self._schema(parameter.get("schema") or {}), bool(parameter.get("required")), _BODY_TYPES[0]
        form = {label: item for (label, place), item in parameters.items() if place == "formData"}
        if not form:
            return None
        if any(item.get("type") == "file" for item in form.values()):
            raise UtcpError("file upload is not supported")
        needed = [label for label, item in form.items() if item.get("required")]
        schema = {"type": "object", "properties": {k: self._parameter_schema(v) for k, v in form.items()}}
        if needed:
            schema["required"] = needed
        return schema, bool(needed), _BODY_TYPES[1]

    # --- security -------------------------------------------------------------------------

    def _security(self, operation: dict) -> dict[str, Any]:
        """``auth`` (and extra ``headers`` when one requirement combines several keys)."""
        requirements = operation.get("security", self.spec.get("security")) or []
        if not requirements or {} in requirements:
            return {}
        reasons = []
        for requirement in requirements:
            try:
                auths = [self._auth(name) for name in requirement]
            except UtcpError as exc:
                reasons.append(str(exc))
                continue
            first, *rest = sorted(auths, key=lambda auth: auth.get("location") == "header")
            if any(auth.get("location") != "header" for auth in rest):
                reasons.append("combines sign-in methods UTCP cannot express")
                continue
            extra = {auth["var_name"]: auth["api_key"] for auth in rest}
            return {"auth": first, **({"headers": extra} if extra else {})}
        raise UtcpError("; ".join(reasons))

    def _auth(self, name: str) -> dict[str, Any]:
        scheme = self._resolve(self.schemes.get(name))
        if not scheme:
            raise UtcpError(f"unknown security scheme {name}")
        # One scheme, one short name. Several schemes are told apart by their own names.
        prefix = "" if len(self.schemes) == 1 else re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_").upper() + "_"
        kind = str(scheme.get("type") or "").lower()
        http_scheme = str(scheme.get("scheme") or "").lower()
        if kind == "apikey":
            return {"auth_type": "api_key", "api_key": f"${{{prefix}API_KEY}}",
                    "var_name": scheme.get("name") or "X-Api-Key", "location": scheme.get("in") or "header"}
        if kind == "basic" or (kind == "http" and http_scheme == "basic"):
            return {"auth_type": "basic", "username": f"${{{prefix}USERNAME}}", "password": f"${{{prefix}PASSWORD}}"}
        if kind == "oauth2":
            flows = scheme.get("flows") or {scheme.get("flow"): scheme}
            flow = flows.get("clientCredentials") or flows.get("application")
            if flow and flow.get("tokenUrl"):
                return {"auth_type": "oauth2", "token_url": urljoin(self.base_url + "/", str(flow["tokenUrl"])),
                        "client_id": f"${{{prefix}CLIENT_ID}}", "client_secret": f"${{{prefix}CLIENT_SECRET}}",
                        "scope": " ".join(flow.get("scopes") or {}) or None}
        if kind in ("oauth2", "openidconnect") or (kind == "http" and http_scheme == "bearer"):
            return {"auth_type": "api_key", "api_key": f"Bearer ${{{prefix}API_KEY}}",
                    "var_name": "Authorization", "location": "header"}
        raise UtcpError(f"security scheme {name} ({kind} {http_scheme}) is not supported")
