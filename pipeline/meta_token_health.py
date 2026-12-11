"""meta_token_health.py - checks the Facebook Page token before publishing (manual Section 9.3).

Fails (exit 1) when the token is invalid or the Page / Instagram account cannot be read.
Warns when the token expires within 7 days or a publishing permission is missing.
Prints only yes/no answers, days and counts. The token itself is never printed.
"""
import datetime as dt
import sys

from pipeline import meta_api
from pipeline.common import PipelineError, log, load_config

NEEDED = {"pages_show_list", "pages_read_engagement", "pages_manage_posts", "instagram_basic",
          "instagram_content_publish"}


def main():
    cfg = load_config()
    ch = cfg["channel"]
    t = meta_api.token()
    info = meta_api.get("debug_token", input_token=t).get("data", {})
    if not info.get("is_valid"):
        raise PipelineError("Meta token is not valid; make a new Page token (setup step 6)")
    exp = int(info.get("expires_at") or 0)
    if exp:
        days = (dt.datetime.fromtimestamp(exp, dt.timezone.utc) - dt.datetime.now(dt.timezone.utc)).days
        log(f"Meta token valid, expires in {days} days")
        if days <= 7:
            log("::warning::Meta token expires within 7 days; make a new long-lived Page token")
    else:
        log("Meta token valid, does not expire")
    if info.get("type") and info["type"] != "PAGE":
        log("::warning::META_PAGE_TOKEN is not a Page token")
    missing = sorted(NEEDED - set(info.get("scopes") or []))
    if missing:
        log("::warning::Meta token is missing permissions: " + ", ".join(missing))
    page = meta_api.get(str(ch["facebook_page_id"]), fields="id")
    ig = meta_api.get(str(ch["instagram_user_id"]), fields="id")
    log(f"Page readable: {page.get('id') == str(ch['facebook_page_id'])}, Instagram readable: {ig.get('id') == str(ch['instagram_user_id'])}")
    try:
        lim = meta_api.get(f"{ch['instagram_user_id']}/content_publishing_limit", fields="quota_usage,config")
        d = (lim.get("data") or [{}])[0]
        log(f"Instagram posts used in 24 h: {d.get('quota_usage', '?')} of {(d.get('config') or {}).get('quota_total', '?')}")
    except PipelineError as e:
        log("::warning::Instagram publishing limit not readable:", e)


if __name__ == "__main__":
    try:
        main()
    except PipelineError as e:
        print("meta token check failed:", e)
        sys.exit(1)
