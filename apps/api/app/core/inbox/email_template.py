"""Editorial HTML and plain-text email template matching the Questo landing page."""

from __future__ import annotations

import base64
import html
from functools import lru_cache
from pathlib import Path
from typing import Any

BANNER_CONTENT_ID = "questo-banner"
LOGO_CONTENT_ID = "questo-logo"
_ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_BANNER_PATH = _ASSETS_DIR / "questo-banner-orange.jpg"
_LOGO_PATH = _ASSETS_DIR / "questo-logo-light.png"

# Status tokens aligned with apps/website-page/src/app/globals.css
_PRIORITY_STYLES: dict[str, tuple[str, str, str]] = {
    "critical": ("#F4E6DA", "#9A4B24", "Critical"),
    "high": ("#F4E6DA", "#9A4B24", "High"),
    "medium": ("#E7E8F1", "#414A75", "Medium"),
    "low": ("#E6ECE4", "#3D5F44", "Low"),
}


@lru_cache(maxsize=2)
def _load_inline_asset(path: Path, filename: str, content_id: str) -> dict[str, str] | None:
    if not path.is_file():
        return None
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return {
        "content": encoded,
        "filename": filename,
        "content_id": content_id,
    }


def load_questo_banner_attachment() -> dict[str, str] | None:
    return _load_inline_asset(_BANNER_PATH, "questo-banner-orange.jpg", BANNER_CONTENT_ID)


def load_questo_logo_attachment() -> dict[str, str] | None:
    return _load_inline_asset(_LOGO_PATH, "questo-logo-light.png", LOGO_CONTENT_ID)


def ticket_url(dashboard_base_url: str, agent_id: str, ticket_id: str) -> str | None:
    base = dashboard_base_url.strip().rstrip("/")
    if not base:
        return None
    return f"{base}/agents/{agent_id}/activity?ticket={ticket_id}"


def settings_url(dashboard_base_url: str, agent_id: str) -> str | None:
    base = dashboard_base_url.strip().rstrip("/")
    if not base:
        return None
    return f"{base}/agents/{agent_id}/settings"


def _format_reason_label(reason_code: str | None) -> str:
    if not reason_code:
        return "Handed over to a person"
    return reason_code.replace("_", " ").strip().capitalize()


def build_escalation_email_payload(
    *,
    ticket_id: str,
    agent_id: str,
    agent_name: str,
    priority: str,
    reason: str,
    reason_code: str | None,
    query: str | None,
    recipient: str,
    from_email: str,
    dashboard_base_url: str = "",
    reply_to: str | None = None,
) -> dict[str, Any]:
    """Build the Resend payload using Questo's editorial dossier style, banner, and light logo."""
    subject = f"[Questo] New hand-off ({ticket_id}) — {agent_name}"
    ticket_link = ticket_url(dashboard_base_url, agent_id, ticket_id)
    prefs_link = settings_url(dashboard_base_url, agent_id)
    reason_label = _format_reason_label(reason_code)
    badge_bg, badge_fg, priority_label = _PRIORITY_STYLES.get(
        priority.lower(), ("#EFEAE1", "#262626", priority.capitalize())
    )

    text_lines = [
        f"HAND-OFF DOSSIER · {ticket_id} · {priority_label.upper()} PRIORITY",
        f"A customer needs a person on {agent_name}.",
        "",
        f"Why it was handed over ({reason_label}):",
        reason,
        "",
    ]
    if query:
        text_lines.extend(["The customer asked:", f'"{query}"', ""])
    if ticket_link:
        text_lines.extend([f"Open ticket in Questo: {ticket_link}"])
    if prefs_link:
        text_lines.extend([f"Notification settings: {prefs_link}"])

    esc_agent = html.escape(agent_name)
    esc_ticket = html.escape(ticket_id)
    esc_priority = html.escape(priority_label)
    esc_priority_upper = html.escape(priority_label.upper())
    esc_reason_label = html.escape(reason_label)
    esc_reason = html.escape(reason)
    preheader_raw = f"{agent_name} · {ticket_id}" + (f' — "{query}"' if query else "")
    esc_preheader = html.escape(preheader_raw[:140])

    banner_attachment = load_questo_banner_attachment()
    logo_attachment = load_questo_logo_attachment()

    banner_row = (
        "<tr><td style='padding:0;line-height:0;font-size:0;'>"
        f"<img src='cid:{BANNER_CONTENT_ID}' width='600' alt='Questo' "
        "style='display:block;width:100%;max-width:600px;height:auto;border:0;"
        "border-radius:6px 6px 0 0;' />"
        "</td></tr>"
        if banner_attachment
        else ""
    )

    logo_cell = (
        f"<img src='cid:{LOGO_CONTENT_ID}' width='34' height='34' alt='Questo' "
        "style='display:block;width:34px;height:34px;border-radius:999px;border:0;' />"
        if logo_attachment
        else "<div style='width:34px;height:34px;border-radius:999px;background:#F5F2EC;"
             "border:1px solid #DCDCD7;color:#262626;font-size:15px;font-weight:600;"
             "line-height:34px;text-align:center;'>Q</div>"
    )

    query_row = ""
    if query:
        query_row = (
            "<tr><td style='padding:16px 20px;border-bottom:1px solid #EAEAE5;'>"
            "<div style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
            "font-size:11px;font-weight:400;letter-spacing:0.06em;text-transform:uppercase;"
            "color:#737373;margin:0 0 8px 0;'>The customer asked</div>"
            "<div style='font-size:15px;line-height:1.6;color:#474744;'>"
            f"&ldquo;{html.escape(query)}&rdquo;</div>"
            "</td></tr>"
        )

    cta_row = ""
    if ticket_link:
        esc_link = html.escape(ticket_link, quote=True)
        cta_row = (
            "<tr><td style='padding:24px 0 6px 0;'>"
            "<table role='presentation' cellpadding='0' cellspacing='0' border='0'><tr>"
            "<td align='center' bgcolor='#262626' style='border-radius:6px;'>"
            f"<a href='{esc_link}' target='_blank' "
            "style='display:inline-block;padding:11px 20px;font-size:13.5px;font-weight:500;"
            "letter-spacing:-0.01em;color:#FFFEFC;text-decoration:none;border-radius:6px;'>"
            "Open ticket in Questo &rarr;</a>"
            "</td>"
            "<td style='padding-left:16px;font-size:13px;color:#737373;'>"
            "Reply appears live in the chat"
            "</td></tr></table></td></tr>"
        )

    footer_left = (
        f"<a href='{html.escape(prefs_link, quote=True)}' style='color:#5E5E5E;text-decoration:none;'>"
        "Notification Settings</a>"
        if prefs_link
        else "Notification Settings"
    )
    footer_right = (
        f"<a href='{html.escape(ticket_link, quote=True)}' style='color:#5E5E5E;text-decoration:none;'>"
        "Activity Inbox</a>"
        if ticket_link
        else "Questo"
    )

    html_body = (
        "<!DOCTYPE html>"
        "<html lang='en'><head><meta charset='utf-8'/>"
        "<meta name='viewport' content='width=device-width,initial-scale=1.0'/>"
        f"<title>{html.escape(subject)}</title>"
        "<style>"
        "@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');"
        "</style></head>"
        "<body style='margin:0;padding:0;background-color:#E9EAE5;"
        "font-family:\"Archivo\",-apple-system,BlinkMacSystemFont,\"Segoe UI\",Roboto,sans-serif;"
        "color:#262626;-webkit-font-smoothing:antialiased;'>"
        f"<div style='display:none;max-height:0;overflow:hidden;opacity:0;'>{esc_preheader}</div>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0' "
        "style='background-color:#E9EAE5;padding:28px 14px;'>"
        "<tr><td align='center'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0' "
        "style='max-width:600px;background-color:#FFFEFC;border:1px solid #D8D8D2;border-radius:6px;'>"
        f"{banner_row}"
        "<tr><td style='padding:18px 28px;border-bottom:1px solid #EAEAE5;'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0'><tr>"
        f"<td width='34' valign='middle' style='width:34px;'>{logo_cell}</td>"
        "<td valign='middle' style='padding-left:10px;'>"
        "<span style='font-size:15px;font-weight:500;letter-spacing:-0.02em;color:#262626;'>Questo</span>"
        "</td>"
        "<td align='right' valign='middle' style='line-height:1.35;'>"
        "<div style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;color:#737373;text-transform:uppercase;letter-spacing:0.05em;'>"
        f"Hand-off alert</div>"
        f"<div style='font-size:12.5px;color:#262626;font-weight:500;'>{esc_agent}</div>"
        "</td></tr></table></td></tr>"
        "<tr><td style='padding:26px 28px 24px 28px;'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0'>"
        "<tr><td style='padding:0 0 18px 0;'>"
        "<span style='display:inline-block;padding:4px 10px;border:1px solid #DCDCD7;"
        "font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:#5E5E5E;'>"
        f"HAND-OFF DOSSIER &middot; {esc_ticket} &middot; {esc_priority_upper}</span>"
        "</td></tr>"
        "<tr><td style='padding:0 0 8px 0;'>"
        "<h1 style='margin:0;font-size:23px;font-weight:400;letter-spacing:-0.028em;"
        f"line-height:1.2;color:#262626;'>A customer needs a person on {esc_agent}.</h1>"
        "</td></tr>"
        "<tr><td style='padding:0 0 22px 0;font-size:15px;line-height:1.55;color:#52524E;'>"
        "Questo held back from guessing and opened a ticket for your team."
        "</td></tr>"
        "<tr><td>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0' "
        "style='border:1px solid #E2E1DC;border-radius:6px;background-color:#FFFEFC;'>"
        "<tr><td style='padding:12px 20px;background-color:#F5F2EC;border-bottom:1px solid #EAEAE5;"
        "border-radius:6px 6px 0 0;'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0'><tr>"
        "<td valign='middle'>"
        "<span style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;letter-spacing:0.05em;text-transform:uppercase;color:#737373;'>Ticket</span>"
        f"&nbsp;&nbsp;<span style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        f"font-size:12px;font-weight:500;color:#262626;'>{esc_ticket}</span>"
        "</td>"
        "<td align='right' valign='middle'>"
        f"<span style='display:inline-block;padding:3px 9px;border-radius:999px;"
        f"background-color:{badge_bg};color:{badge_fg};"
        "font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        f"font-size:11px;font-weight:500;'>{esc_priority}</span>"
        "&nbsp;"
        "<span style='display:inline-block;padding:3px 9px;border-radius:999px;"
        "background-color:#F4E6DA;color:#9A4B24;"
        "font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;font-weight:500;'>Unclaimed</span>"
        "</td></tr></table></td></tr>"
        "<tr><td style='padding:15px 20px;border-bottom:1px solid #EAEAE5;'>"
        "<div style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:#737373;"
        "margin:0 0 8px 0;'>Reason</div>"
        "<span style='display:inline-block;padding:3px 10px;border-radius:6px;"
        "background-color:#E7E8F1;color:#414A75;"
        "font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        f"font-size:12px;font-weight:500;'>{esc_reason_label}</span>"
        "</td></tr>"
        "<tr><td style='padding:15px 20px;border-bottom:1px solid #EAEAE5;'>"
        "<div style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:#737373;"
        "margin:0 0 6px 0;'>Summary</div>"
        f"<div style='font-size:14.5px;line-height:1.55;color:#262626;'>{esc_reason}</div>"
        "</td></tr>"
        f"{query_row}"
        "<tr><td style='padding:12px 20px;background-color:#FFFEFC;border-radius:0 0 6px 6px;'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0'><tr>"
        "<td style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;color:#737373;'>Nobody has claimed this</td>"
        "<td align='right' style='font-family:\"IBM Plex Mono\",SFMono-Regular,Consolas,monospace;"
        "font-size:11px;color:#737373;'>Handoff channel: Widget chat</td>"
        "</tr></table></td></tr>"
        "</table></td></tr>"
        f"{cta_row}"
        "</table></td></tr>"
        "<tr><td style='padding:16px 28px;border-top:1px solid #EAEAE5;'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' border='0'><tr>"
        f"<td style='font-size:12.5px;color:#5E5E5E;'>{footer_left}</td>"
        f"<td align='right' style='font-size:12.5px;color:#5E5E5E;'>{footer_right}</td>"
        "</tr></table></td></tr>"
        "</table></td></tr></table></body></html>"
    )

    attachments = [
        item
        for item in (banner_attachment, logo_attachment)
        if item is not None
    ]
    payload: dict[str, Any] = {
        "from": from_email,
        "to": [recipient],
        "subject": subject,
        "html": html_body,
        "text": "\n".join(text_lines),
    }
    if reply_to and reply_to.strip():
        payload["reply_to"] = reply_to.strip()
    if attachments:
        payload["attachments"] = attachments
    return payload
