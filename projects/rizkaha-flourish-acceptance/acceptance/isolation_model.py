"""Local model of the required Rizkaha/FLOURISH persistence contract.

NOT the original product. It proves the acceptance logic we will run against
the real repo once access opens: owner save -> re-auth -> server read,
cross-user denial, and fail-closed writes when Admin credentials are absent
(the documented production behaviour: HTTP 503, no silent localStorage save).
"""
from dataclasses import dataclass, field


class Denied(Exception):
    pass


class FailClosed(Exception):
    """Raised instead of pretending a write succeeded (maps to HTTP 503)."""
    status = 503


@dataclass
class Store:
    docs: dict = field(default_factory=dict)  # uid -> profile dict
    admin_configured: bool = True

    def save_profile(self, auth_uid, target_uid, data):
        if not self.admin_configured:
            raise FailClosed("Firebase Admin credentials absent")
        if not auth_uid or auth_uid != target_uid:
            raise Denied("write denied: not owner")
        # Durable write acknowledgement: only return after the store holds it.
        self.docs[target_uid] = dict(data)
        if self.docs.get(target_uid) != data:
            raise FailClosed("write not acknowledged")
        return {"ok": True, "uid": target_uid}

    def read_profile(self, auth_uid, target_uid):
        if not auth_uid or auth_uid != target_uid:
            raise Denied("read denied: not owner")
        return dict(self.docs[target_uid])

    def delete_profile(self, auth_uid, target_uid):
        if not auth_uid or auth_uid != target_uid:
            raise Denied("delete denied: not owner")
        self.docs.pop(target_uid, None)
