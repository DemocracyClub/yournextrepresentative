from urllib.parse import urlsplit, urlunsplit


def clean_url(source, params_to_remove):
    """
    If `source` parses as a URL, remove the specified query params
    from it. Anything else is returned unchanged.
    """
    try:
        parts = urlsplit(source)
    except ValueError:
        return source

    if not (parts.scheme and parts.netloc and parts.query):
        return source

    params = parts.query.split("&")
    kept = [p for p in params if p.split("=", 1)[0] not in params_to_remove]
    if len(kept) == len(params):
        return source

    return urlunsplit(parts._replace(query="&".join(kept)))


def clean_modgov_url(source):
    WAF_PARAMS = ("afd_azwaf_tok",)
    return clean_url(source, WAF_PARAMS)
