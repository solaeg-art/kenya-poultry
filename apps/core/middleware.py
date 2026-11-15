class NoStoreMiddleware:
    """Pages may show farmer data, so nothing is cached on the helper's
    device (TB7; TASK-001 in-scope: no-store caching on farmer pages)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not request.path.startswith("/static/"):
            response["Cache-Control"] = "no-store, private"
            response["Pragma"] = "no-cache"
        return response
