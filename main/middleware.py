from django.http import HttpResponsePermanentRedirect


class CanonicalDomainMiddleware:
    canonical_domain = "www.stanfordeduai.uz"
    redirect_domains = {"stanfordeduai.uz"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host().split(":", 1)[0].rstrip(".").lower()
        if host in self.redirect_domains:
            return HttpResponsePermanentRedirect(
                f"https://{self.canonical_domain}{request.get_full_path()}"
            )
        return self.get_response(request)
