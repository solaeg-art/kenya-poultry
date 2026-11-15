def session_role(request):
    actor = getattr(request, "actor", None)
    return {"actor": actor}
