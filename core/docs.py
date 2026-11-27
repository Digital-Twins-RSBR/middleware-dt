from ninja.openapi.docs import Swagger


class MidDiTSSwagger(Swagger):
    """Use local Ninja assets and a project-specific documentation shell."""

    template = "core/api_docs.html"

    def __init__(self):
        super().__init__(settings={
            "filter": True,
            "displayRequestDuration": True,
            "docExpansion": "list",
            "defaultModelsExpandDepth": -1,
            "persistAuthorization": False,
            "tryItOutEnabled": False,
        })
