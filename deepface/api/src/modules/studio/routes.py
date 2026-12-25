# built-in dependencies
from typing import Any, Dict, Tuple, Union

# 3rd party dependencies
from flask import Blueprint, Response, request

# project dependencies
from deepface.api.src.dependencies.container import Container
from deepface.api.src.dependencies.variables import Variables
from deepface.api.src.modules.core.routes import extract_image_from_request
from deepface.api.src.modules.studio import service

studio_blueprint = Blueprint("studio_routes", __name__)

# route decorators are untyped for mypy when flask, which comes with the api extra, is missing

UNAUTHORIZED = {"message": "Invalid or missing authentication token"}

JsonResponse = Tuple[Dict[str, Any], int]


# pylint: disable=broad-except


@studio_blueprint.route("/config", methods=["GET"])  # type: ignore[misc]
def config() -> JsonResponse:
    variables: Variables = studio_blueprint.variables  # type: ignore[attr-defined]
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    return service.get_config(variables, container.auth_service.is_auth_enabled)


@studio_blueprint.route("/people", methods=["GET"])  # type: ignore[misc]
def list_people() -> JsonResponse:
    variables: Variables = studio_blueprint.variables  # type: ignore[attr-defined]
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    return service.list_people(variables, request.args)  # type: ignore[no-any-return]


@studio_blueprint.route("/people/groups", methods=["GET"])  # type: ignore[misc]
def list_people_groups() -> JsonResponse:
    variables: Variables = studio_blueprint.variables  # type: ignore[attr-defined]
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    return service.list_people_groups(variables, request.args)  # type: ignore[no-any-return]


@studio_blueprint.route("/people", methods=["DELETE"])  # type: ignore[misc]
def delete_people() -> JsonResponse:
    variables: Variables = studio_blueprint.variables  # type: ignore[attr-defined]
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    return service.delete_people(variables, request.args)  # type: ignore[no-any-return]


@studio_blueprint.route("/people/<int:identity_id>", methods=["DELETE"])  # type: ignore[misc]
def delete_person(identity_id: int) -> JsonResponse:
    variables: Variables = studio_blueprint.variables  # type: ignore[attr-defined]
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    return service.delete_person(variables, identity_id)  # type: ignore[no-any-return]


@studio_blueprint.route("/people/<int:identity_id>/thumbnail", methods=["GET"])  # type: ignore[misc]
def thumbnail(identity_id: int) -> Union[Response, JsonResponse]:
    variables: Variables = studio_blueprint.variables  # type: ignore[attr-defined]
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    body, status_code = service.get_thumbnail(variables, identity_id)
    if status_code != 200:
        return body, status_code  # type: ignore[no-any-return]

    response = Response(body, mimetype="image/png")
    response.headers["Cache-Control"] = service.THUMBNAIL_CACHE_CONTROL
    return response


@studio_blueprint.route("/index/status", methods=["GET"])  # type: ignore[misc]
def index_status() -> JsonResponse:
    variables: Variables = studio_blueprint.variables  # type: ignore[attr-defined]
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    return service.get_index_status(variables, request.args)  # type: ignore[no-any-return]


@studio_blueprint.route("/extract_faces", methods=["POST"])  # type: ignore[misc]
def extract_faces() -> JsonResponse:
    container: Container = studio_blueprint.container  # type: ignore[attr-defined]
    if not container.auth_service.validate(request.headers):
        return UNAUTHORIZED, 401

    input_args = (request.is_json and request.get_json()) or (
        request.form and request.form.to_dict()
    )

    try:
        img = extract_image_from_request("img")
    except Exception as err:
        return {"error": str(err)}, 400

    return service.extract_faces(img, input_args or {})
