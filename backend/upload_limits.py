from fastapi import Request
from fastapi.routing import APIRoute  

from backend.config.config import MAX_MULTIPART_PART_SIZE, UPLOAD_FORM_MAX_FIELDS, UPLOAD_FORM_MAX_FILES

class LimitedMultipartRoute(APIRoute):
    """
    Starlette 1.9 limiteaza implicit fiecare parte multipla la 1 MiB.
    FastAPI apelează Request.form() fără argumente, de aceea pre-parsăm
    formularul aici cu limitele proiectului.

    Request._form este cache-uit, deci handlerul FastAPI va refolosi
    formularul parsat și nu va aplica din nou limitele implicite.
    """

    def get_route_handler(self):
        original_route_handler = super().get_route_handler()

        async def custom_route_handler(request: Request):
            content_type = request.headers.get("content-type", "")

            if content_type.lower().startswith("multipart/form-data"):
                await request.form(
                    max_files=UPLOAD_FORM_MAX_FILES,
                    max_fields=UPLOAD_FORM_MAX_FIELDS,
                    max_part_size=MAX_MULTIPART_PART_SIZE,

                )

            return await original_route_handler(request)
        
        return custom_route_handler
    