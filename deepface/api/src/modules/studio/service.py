# built-in dependencies
import os
import traceback
from typing import Any, Callable, Dict, List, Mapping, Optional, Set, Tuple, cast

# 3rd party dependencies
import cv2
import numpy as np
from numpy.typing import NDArray

# project dependencies
from deepface import DeepFace, __version__
from deepface.api.src.dependencies.variables import Variables
from deepface.api.src.modules.core.service import to_native
from deepface.commons import backend_utils, folder_utils
from deepface.commons.logger import Logger
from deepface.modules.database.inventory import database_inventory
from deepface.modules.database.types import Database, EmbeddingFilters

logger = Logger()


# pylint: disable=broad-except, too-many-positional-arguments

# display name of a model or a detector, and the file name prefix of its weights
WEIGHTS_CATALOG: List[Tuple[str, str]] = [
    # facial recognition
    ("VGG-Face", "vgg_face_weights"),
    ("Facenet", "facenet_weights"),
    ("Facenet512", "facenet512_weights"),
    ("OpenFace", "openface_weights"),
    ("DeepFace", "VGGFace2_DeepFace_weights"),
    ("DeepID", "deepid"),
    ("ArcFace", "arcface_weights"),
    ("Dlib", "dlib_face_recognition_resnet_model_v1"),
    ("Buffalo_L", "buffalo_l/webface_r50"),
    ("SFace", "face_recognition_sface"),
    ("GhostFaceNet", "ghostfacenet_v1"),
    # face detection
    ("opencv", "haarcascade_frontalface_default"),
    ("ssd", "res10_300x300_ssd_iter_140000"),
    ("yunet", "face_detection_yunet"),
    ("centerface", "centerface"),
    ("mtcnn", "mtcnn_onet"),
    ("dlib", "shape_predictor_5_face_landmarks"),
    ("yolov8n", "yolov8n-face"),
    ("yolov8m", "yolov8m-face"),
    ("yolov8l", "yolov8l-face"),
    ("yolov11n", "yolov11n-face"),
    ("yolov11s", "yolov11s-face"),
    ("yolov11m", "yolov11m-face"),
    ("yolov11l", "yolov11l-face"),
    ("yolov12n", "yolov12n-face"),
    ("yolov12s", "yolov12s-face"),
    ("yolov12m", "yolov12m-face"),
    ("yolov12l", "yolov12l-face"),
    # facial attributes
    ("Age", "age_model_weights"),
    ("Gender", "gender_model_weights"),
    ("Emotion", "facial_expression_model_weights"),
    ("Race", "race_model_single_batch"),
    # anti spoofing
    ("Fasnet", "2.7_80x80_MiniFASNetV2"),
]

MAX_PAGE_SIZE = 500
MAX_RECORD_ID = 2**63 - 1  # the largest integer sqlite can hold
DEFAULT_PAGE_SIZE = 50
THUMBNAIL_CACHE_CONTROL = "private, max-age=86400"
CONNECTION_DETAILS_ERROR = (
    "Database connection details must be provided in `DEEPFACE_CONNECTION_DETAILS`"
    " environment variables"
)


class InvalidArgument(ValueError):
    """A request argument is malformed, which is the caller's mistake and answers with 400."""


def parse_bool_arg(value: Optional[str], name: str) -> Optional[bool]:
    """
    Parse a boolean query argument. Python's bool("false") is True, so strings are matched.
    Args:
        value (str): raw argument, or None when it was not sent.
        name (str): argument name, used in the error message.
    Returns:
        bool, or None when the argument was not sent.
    Raises:
        InvalidArgument: if the value is anything but true, false, 1 or 0.
    """
    if value is None:
        return None
    lowered = value.strip().lower()
    if lowered in ("true", "1"):
        return True
    if lowered in ("false", "0"):
        return False
    raise InvalidArgument(f"{name} must be true or false")


def _parse_int_arg(
    value: Optional[str], name: str, default: int, minimum: int, maximum: Optional[int]
) -> int:
    if value is None:
        return default
    try:
        number = int(value)
    except ValueError as err:
        raise InvalidArgument(_int_message(name, minimum, maximum)) from err
    if number < minimum or (maximum is not None and number > maximum):
        raise InvalidArgument(_int_message(name, minimum, maximum))
    return number


def _int_message(name: str, minimum: int, maximum: Optional[int]) -> str:
    if maximum is None:
        return f"{name} must be an integer of {minimum} or more"
    return f"{name} must be an integer from {minimum} to {maximum}"


def parse_filters(args: Mapping[str, str]) -> EmbeddingFilters:
    """
    Build the embedding filters from query arguments. Missing arguments match anything.
    """
    filters: EmbeddingFilters = {}
    if args.get("model_name"):
        filters["model_name"] = args["model_name"]
    if args.get("detector_backend"):
        filters["detector_backend"] = args["detector_backend"]
    aligned = parse_bool_arg(args.get("aligned"), "aligned")
    if aligned is not None:
        filters["aligned"] = aligned
    l2_normalized = parse_bool_arg(args.get("l2_normalized"), "l2_normalized")
    if l2_normalized is not None:
        filters["l2_normalized"] = l2_normalized
    return filters


def _run(
    database_type: str, action: str, job: Callable[[], Tuple[Any, int]]
) -> Tuple[Any, int]:
    """
    Run a job and map its failures to the error responses of the api.
    """
    try:
        return job()
    except InvalidArgument as err:
        return {"error": str(err)}, 400
    except NotImplementedError:
        return {"error": f"{database_type} does not support this endpoint yet"}, 501
    except Exception as err:
        tb_str = traceback.format_exc()
        logger.error(str(err))
        logger.error(tb_str)
        return {"error": f"Exception while {action}: {str(err)} - {tb_str}"}, 400


def _run_with_db(
    variables: Variables, action: str, job: Callable[[Database], Tuple[Any, int]]
) -> Tuple[Any, int]:
    """
    Run a job with a database client that is opened for this request and always closed.
    """

    def with_client() -> Tuple[Any, int]:
        if variables.conection_details is None:
            return {"error": CONNECTION_DETAILS_ERROR}, 500
        client = database_inventory[variables.database_type]["client"](
            connection_details=variables.conection_details
        )
        try:
            return job(client)
        finally:
            client.close()

    return _run(variables.database_type, action, with_client)


def _downloaded_weight_files() -> List[str]:
    """
    Weight files relative to the weights folder, with forward slashes (for example
    `buffalo_l/webface_r50.onnx` for weights kept in a subfolder).
    """
    weights_path = os.path.join(folder_utils.get_deepface_home(), ".deepface", "weights")
    found: List[str] = []
    for root, _, file_names in os.walk(weights_path):
        relative_root = os.path.relpath(root, weights_path)
        for file_name in file_names:
            relative = file_name if relative_root == "." else os.path.join(relative_root, file_name)
            found.append(relative.replace(os.sep, "/"))
    return found


def get_config(variables: Variables, auth_enabled: bool) -> Tuple[Dict[str, Any], int]:
    """
    Describe the running api, without its token or connection details.
    """
    files = _downloaded_weight_files()
    return {
        "version": __version__,
        "backend_engine": backend_utils.get_backend_engine(),
        "database_type": variables.database_type,
        "auth_enabled": auth_enabled,
        "models_downloaded": [
            name
            for name, prefix in WEIGHTS_CATALOG
            if any(file_name.startswith(prefix) for file_name in files)
        ],
    }, 200


def list_people(variables: Variables, args: Mapping[str, str]) -> Tuple[Any, int]:
    def job(client: Database) -> Tuple[Any, int]:
        filters = parse_filters(args)
        limit = _parse_int_arg(args.get("limit"), "limit", DEFAULT_PAGE_SIZE, 0, MAX_PAGE_SIZE)
        offset = _parse_int_arg(args.get("offset"), "offset", 0, 0, None)
        total, people = client.list_embeddings(
            filters,
            name_contains=args.get("img_name") or None,
            limit=limit,
            offset=offset,
            # not normalised to None: an empty name has to match nothing, not everything
            name_exact=args.get("exact_name"),
        )
        return {"total": total, "people": people}, 200

    return _run_with_db(variables, "listing people", job)


def list_people_groups(variables: Variables, args: Mapping[str, str]) -> Tuple[Any, int]:
    def job(client: Database) -> Tuple[Any, int]:
        filters = parse_filters(args)
        limit = _parse_int_arg(args.get("limit"), "limit", DEFAULT_PAGE_SIZE, 0, MAX_PAGE_SIZE)
        offset = _parse_int_arg(args.get("offset"), "offset", 0, 0, None)
        total_people, total_faces, people = client.list_people_groups(
            filters, name_contains=args.get("img_name") or None, limit=limit, offset=offset
        )
        return {"total_people": total_people, "total_faces": total_faces, "people": people}, 200

    return _run_with_db(variables, "grouping people", job)


def delete_person(variables: Variables, identity_id: int) -> Tuple[Any, int]:
    def job(client: Database) -> Tuple[Any, int]:
        if client.delete_embeddings(ids=[identity_id]) == 0:
            return {"error": f"No face found with id {identity_id}"}, 404
        return {"deleted": 1}, 200

    return _run_with_db(variables, "deleting a face", job)


def delete_people(variables: Variables, args: Mapping[str, str]) -> Tuple[Any, int]:
    def job(client: Database) -> Tuple[Any, int]:
        img_name = args.get("img_name")
        if not img_name:
            raise InvalidArgument("img_name is required")
        # only records up to this id, so ones enrolled after the caller counted survive
        max_id = None
        if args.get("max_id") is not None:
            max_id = _parse_int_arg(args["max_id"], "max_id", 0, 0, MAX_RECORD_ID)
        deleted = client.delete_embeddings(
            img_name=img_name, filters=parse_filters(args), max_id=max_id
        )
        return {"deleted": deleted}, 200

    return _run_with_db(variables, "deleting a person", job)


def to_uint8(face: NDArray[Any]) -> NDArray[np.uint8]:
    """
    Turn a stored face into displayable pixels. Faces within [0, 1] are scaled by 255, and
    any other range is min-max scaled.
    """
    face = face.astype(np.float64)
    low, high = float(face.min()), float(face.max())
    if low >= 0.0 and high <= 1.0:
        scaled = face * 255.0
    elif high > low:
        scaled = (face - low) / (high - low) * 255.0
    else:
        scaled = np.zeros_like(face)
    return np.clip(scaled, 0, 255).astype(np.uint8)


def get_thumbnail(variables: Variables, identity_id: int) -> Tuple[Any, int]:
    """
    Encode the stored face as png. Stored faces are already BGR, so colors are not swapped.
    On success the body is the png bytes.
    """

    def job(client: Database) -> Tuple[Any, int]:
        stored = client.fetch_face(identity_id)
        if stored is None:
            return {"error": f"No face found with id {identity_id}"}, 404
        face_bytes, shape = stored
        face = np.frombuffer(face_bytes, dtype=np.float32).reshape(shape)
        ok, encoded = cv2.imencode(".png", to_uint8(face))
        if not ok:
            raise ValueError("face could not be encoded as png")
        return encoded.tobytes(), 200

    return _run_with_db(variables, "creating a thumbnail", job)


def get_index_status(variables: Variables, args: Mapping[str, str]) -> Tuple[Any, int]:
    """
    Compare the ids in the faiss index with the stored ones. Counts alone would miss
    "delete one, enroll one", so the index is stale when any id is on one side only.
    """

    def job(client: Database) -> Tuple[Any, int]:
        model_name = args.get("model_name") or "VGG-Face"
        detector_backend = args.get("detector_backend") or "opencv"
        aligned = parse_bool_arg(args.get("aligned"), "aligned")
        l2_normalized = parse_bool_arg(args.get("l2_normalized"), "l2_normalized")
        # defaults are the ones of /build/index
        aligned = True if aligned is None else aligned
        l2_normalized = False if l2_normalized is None else l2_normalized
        filters: EmbeddingFilters = {
            "model_name": model_name,
            "detector_backend": detector_backend,
            "aligned": aligned,
            "l2_normalized": l2_normalized,
        }

        info = client.get_index_info(model_name, detector_backend, aligned, l2_normalized)
        if info is None:
            stored_count, _ = client.list_embeddings(filters, limit=0)
            return {
                "exists": False,
                "built_at": None,
                "indexed_count": 0,
                "stored_count": stored_count,
                "stale": stored_count > 0,
                "changes": stored_count,
            }, 200

        import faiss

        index: Any = faiss.deserialize_index(
            np.frombuffer(info["index_data"], dtype=np.uint8)
        )
        indexed_ids: Set[int] = {int(i) for i in faiss.vector_to_array(index.id_map)}
        stored_count, rows = client.list_embeddings(filters, limit=None)
        changes = len(indexed_ids.symmetric_difference(row["id"] for row in rows))
        return {
            "exists": True,
            "built_at": info["updated_at"],
            "indexed_count": len(indexed_ids),
            "stored_count": stored_count,
            "stale": changes > 0,
            "changes": changes,
        }, 200

    return _run_with_db(variables, "reading the index status", job)


def _to_bool(value: Any, name: str, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        parsed = parse_bool_arg(value, name)
        return default if parsed is None else parsed
    raise InvalidArgument(f"{name} must be true or false")


def extract_faces(img: Any, input_args: Mapping[str, Any]) -> Tuple[Dict[str, Any], int]:
    """
    Detect faces and describe them, without their pixels.
    """
    try:
        try:
            expand_percentage = int(input_args.get("expand_percentage") or 0)
        except (TypeError, ValueError) as err:
            raise InvalidArgument("expand_percentage must be an integer") from err

        faces = cast(
            List[Dict[str, Any]],
            DeepFace.extract_faces(
                img_path=img,
                detector_backend=input_args.get("detector_backend") or "opencv",
                enforce_detection=_to_bool(
                    input_args.get("enforce_detection"), "enforce_detection", True
                ),
                align=_to_bool(input_args.get("align"), "align", True),
                expand_percentage=expand_percentage,
                anti_spoofing=_to_bool(input_args.get("anti_spoofing"), "anti_spoofing", False),
            ),
        )
        results = [{k: v for k, v in face.items() if k != "face"} for face in faces]
        return to_native({"results": results}), 200
    except InvalidArgument as err:
        return {"error": str(err)}, 400
    except Exception as err:
        tb_str = traceback.format_exc()
        logger.error(str(err))
        logger.error(tb_str)
        return {"error": f"Exception while extracting faces: {str(err)} - {tb_str}"}, 400
