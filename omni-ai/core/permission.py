"""
O.M.N.I. AI — Permission Manager
Asks for user permission before executing any action.
Supports different permission levels and auto-approve rules.
"""

import json
import os
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Callable, Dict, Any, List
from enum import Enum
from dataclasses import dataclass, field, asdict


class PermissionLevel(Enum):
    """Permission levels for different action types."""
    SAFE = "safe"              # Read-only, no side effects
    LOW = "low"                # File writes, non-destructive
    MEDIUM = "medium"          # Code execution, network requests
    HIGH = "high"              # System commands, file deletion
    CRITICAL = "critical"      # Irreversible operations


class PermissionStatus(Enum):
    """Status of a permission request."""
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    AUTO_APPROVED = "auto_approved"
    TIMED_OUT = "timed_out"


@dataclass
class PermissionRequest:
    """A request for permission to perform an action."""
    id: str
    module: str
    action: str
    description: str
    details: Dict[str, Any]
    level: PermissionLevel
    status: PermissionStatus = PermissionStatus.PENDING
    timestamp: str = ""
    response_time: Optional[str] = None

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()

    def to_dict(self):
        d = asdict(self)
        d['level'] = self.level.value
        d['status'] = self.status.value
        return d


@dataclass
class AutoApproveRule:
    """Rule for auto-approving certain actions."""
    module: str
    action_pattern: str
    max_level: PermissionLevel
    expires_hours: int = 24
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()

    def is_expired(self):
        created = datetime.fromisoformat(self.created_at)
        return datetime.now() > created + timedelta(hours=self.expires_hours)


class PermissionManager:
    """
    Manages permissions for all AI actions.
    Always asks before executing. Supports auto-approve rules.
    """

    # Action level mappings
    ACTION_LEVELS = {
        # Safe actions (read-only)
        "read_file": PermissionLevel.SAFE,
        "list_files": PermissionLevel.SAFE,
        "search_web": PermissionLevel.SAFE,
        "get_weather": PermissionLevel.SAFE,
        "read_config": PermissionLevel.SAFE,

        # Low risk (writes, non-destructive)
        "write_file": PermissionLevel.LOW,
        "create_directory": PermissionLevel.LOW,
        "generate_image": PermissionLevel.LOW,
        "generate_text": PermissionLevel.LOW,
        "save_response": PermissionLevel.LOW,

        # Medium risk (execution, network)
        "run_code": PermissionLevel.MEDIUM,
        "execute_command": PermissionLevel.MEDIUM,
        "install_package": PermissionLevel.MEDIUM,
        "api_request": PermissionLevel.MEDIUM,
        "download_file": PermissionLevel.MEDIUM,
        "start_server": PermissionLevel.MEDIUM,
        "build_app": PermissionLevel.MEDIUM,

        # High risk (destructive)
        "delete_file": PermissionLevel.HIGH,
        "modify_system": PermissionLevel.HIGH,
        "send_message": PermissionLevel.HIGH,
        "publish_site": PermissionLevel.HIGH,

        # Critical (irreversible)
        "format_storage": PermissionLevel.CRITICAL,
        "factory_reset": PermissionLevel.CRITICAL,
        "delete_account": PermissionLevel.CRITICAL,
    }

    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.rules_file = os.path.join(config_dir, "permission_rules.json")
        self.history_file = os.path.join(config_dir, "permission_history.json")
        self.auto_approve_rules: List[AutoApproveRule] = []
        self.history: List[Dict] = []
        self.pending_request: Optional[PermissionRequest] = None
        self._input_callback: Optional[Callable] = None
        self._display_callback: Optional[Callable] = None
        self._load_rules()
        self._load_history()

    def set_callbacks(self, input_fn: Callable, display_fn: Callable):
        """Set input and display callbacks for the current interface."""
        self._input_callback = input_fn
        self._display_callback = display_fn

    def get_action_level(self, module: str, action: str) -> PermissionLevel:
        """Get the permission level for a given action."""
        # Check if there's an explicit mapping
        if action in self.ACTION_LEVELS:
            return self.ACTION_LEVELS[action]
        # Default to medium for unknown actions
        return PermissionLevel.MEDIUM

    def request_permission(
        self,
        module: str,
        action: str,
        description: str,
        details: Dict[str, Any] = None,
        level: Optional[PermissionLevel] = None,
        callback: Optional[Callable] = None
    ) -> PermissionRequest:
        """
        Request permission to perform an action.
        Returns a PermissionRequest with the decision.
        """
        if level is None:
            level = self.get_action_level(module, action)

        req_id = hashlib.md5(
            f"{module}{action}{datetime.now().isoformat()}".encode()
        ).hexdigest()[:8]

        request = PermissionRequest(
            id=req_id,
            module=module,
            action=action,
            description=description,
            details=details or {},
            level=level
        )

        # Check auto-approve rules
        if self._check_auto_approve(module, action, level):
            request.status = PermissionStatus.AUTO_APPROVED
            self._log_request(request)
            return request

        # Ask the user
        self.pending_request = request
        decision = self._ask_user(request)

        if decision:
            request.status = PermissionStatus.APPROVED
        else:
            request.status = PermissionStatus.DENIED

        request.response_time = datetime.now().isoformat()
        self._log_request(request)
        self.pending_request = None

        # Execute callback if provided and approved
        if decision and callback:
            callback()

        return request

    def _check_auto_approve(
        self, module: str, action: str, level: PermissionLevel
    ) -> bool:
        """Check if an action matches any auto-approve rules."""
        # Remove expired rules
        self.auto_approve_rules = [
            r for r in self.auto_approve_rules if not r.is_expired()
        ]

        for rule in self.auto_approve_rules:
            if rule.module == module or rule.module == "*":
                if action.startswith(rule.action_pattern) or rule.action_pattern == "*":
                    level_order = list(PermissionLevel)
                    if level_order.index(level) <= level_order.index(rule.max_level):
                        return True
        return False

    def _ask_user(self, request: PermissionRequest) -> bool:
        """Ask the user for permission. Returns True if approved."""
        level_colors = {
            PermissionLevel.SAFE: "🟢",
            PermissionLevel.LOW: "🟡",
            PermissionLevel.MEDIUM: "🟠",
            PermissionLevel.HIGH: "🔴",
            PermissionLevel.CRITICAL: "⛔",
        }

        icon = level_colors.get(request.level, "❓")

        message = f"""
╔══════════════════════════════════════════════════╗
║  {icon} PERMISSION REQUEST — {request.level.value.upper():8s}             ║
╠══════════════════════════════════════════════════╣
║  Module:  {request.module:38s} ║
║  Action:  {request.action:38s} ║
║  {request.description[:48]:48s} ║
╠══════════════════════════════════════════════════╣"""

        if request.details:
            for key, value in list(request.details.items())[:3]:
                val_str = f"{key}: {str(value)[:40]}"
                message += f"\n║  {val_str:46s} ║"

        message += f"""
╠══════════════════════════════════════════════════╣
║  [y] Approve    [n] Deny    [a] Auto-approve    ║
║  [d] Details    [e] Edit    [s] Session-approve  ║
╚══════════════════════════════════════════════════╝"""

        if self._display_callback:
            self._display_callback(message)

        while True:
            if self._input_callback:
                choice = self._input_callback("  Your choice: ").strip().lower()
            else:
                choice = input("  Your choice: ").strip().lower()

            if choice in ('y', 'yes', 'approve'):
                return True
            elif choice in ('n', 'no', 'deny'):
                return False
            elif choice in ('a', 'auto'):
                # Add auto-approve rule
                self.add_auto_approve_rule(
                    request.module, request.action, request.level, 24
                )
                if self._display_callback:
                    self._display_callback("  ✅ Auto-approve rule added for 24 hours")
                return True
            elif choice in ('d', 'details'):
                detail_msg = "\n  📋 Full Details:\n"
                detail_msg += f"  Request ID: {request.id}\n"
                detail_msg += f"  Timestamp:  {request.timestamp}\n"
                for k, v in request.details.items():
                    detail_msg += f"  {k}: {v}\n"
                if self._display_callback:
                    self._display_callback(detail_msg)
            elif choice in ('s', 'session'):
                # Approve for this session (until restart)
                self.add_auto_approve_rule(
                    request.module, "*", request.level, 24
                )
                if self._display_callback:
                    self._display_callback("  ✅ Session approval added")
                return True
            elif choice in ('e', 'edit'):
                if self._display_callback:
                    self._display_callback("  📝 Edit the details and resubmit")
                return False
            else:
                if self._display_callback:
                    self._display_callback("  ❓ Please enter y/n/a/d/e/s")

    def add_auto_approve_rule(
        self,
        module: str,
        action_pattern: str,
        max_level: PermissionLevel,
        expires_hours: int = 24
    ):
        """Add an auto-approve rule."""
        rule = AutoApproveRule(
            module=module,
            action_pattern=action_pattern,
            max_level=max_level,
            expires_hours=expires_hours
        )
        self.auto_approve_rules.append(rule)
        self._save_rules()

    def _log_request(self, request: PermissionRequest):
        """Log a permission request to history."""
        self.history.append(request.to_dict())
        self._save_history()

    def _save_rules(self):
        """Save auto-approve rules to file."""
        os.makedirs(self.config_dir, exist_ok=True)
        rules_data = []
        for r in self.auto_approve_rules:
            rules_data.append({
                "module": r.module,
                "action_pattern": r.action_pattern,
                "max_level": r.max_level.value,
                "expires_hours": r.expires_hours,
                "created_at": r.created_at
            })
        with open(self.rules_file, 'w') as f:
            json.dump(rules_data, f, indent=2)

    def _load_rules(self):
        """Load auto-approve rules from file."""
        if os.path.exists(self.rules_file):
            try:
                with open(self.rules_file, 'r') as f:
                    rules_data = json.load(f)
                for r in rules_data:
                    self.auto_approve_rules.append(AutoApproveRule(
                        module=r["module"],
                        action_pattern=r["action_pattern"],
                        max_level=PermissionLevel(r["max_level"]),
                        expires_hours=r["expires_hours"],
                        created_at=r["created_at"]
                    ))
            except (json.JSONDecodeError, KeyError):
                pass

    def _save_history(self):
        """Save permission history to file."""
        os.makedirs(self.config_dir, exist_ok=True)
        # Keep only last 500 entries
        self.history = self.history[-500:]
        with open(self.history_file, 'w') as f:
            json.dump(self.history, f, indent=2)

    def _load_history(self):
        """Load permission history from file."""
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r') as f:
                    self.history = json.load(f)
            except json.JSONDecodeError:
                self.history = []

    def get_stats(self) -> Dict:
        """Get permission statistics."""
        stats = {
            "total_requests": len(self.history),
            "approved": 0,
            "denied": 0,
            "auto_approved": 0,
            "active_rules": len(self.auto_approve_rules),
        }
        for req in self.history:
            status = req.get("status", "")
            if status == "approved":
                stats["approved"] += 1
            elif status == "denied":
                stats["denied"] += 1
            elif status == "auto_approved":
                stats["auto_approved"] += 1
        return stats
