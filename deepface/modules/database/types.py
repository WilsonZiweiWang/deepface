# built-in dependencies
from typing import Any, Dict, List, Union, Optional, Tuple, TypedDict
from abc import ABC, abstractmethod


class EmbeddingFilters(TypedDict, total=False):
    model_name: str
    detector_backend: str
    aligned: bool
    l2_normalized: bool


# pylint: disable=unnecessary-pass, too-many-positional-arguments
class Database(ABC):
    @abstractmethod
    def __init__(
        self,
        connection_details: Optional[Union[str, Dict[str, Any]]] = None,
        connection: Any = None,
    ):
        """
        Initialize the database client with connection details or an existing connection.
        """
        pass

    @abstractmethod
    def initialize_database(self, **kwargs: Any) -> None:
        """
        Ensure that the embeddings table or indexes exist in the database.
        """
        pass

    @abstractmethod
    def insert_embeddings(self, embeddings: List[Dict[str, Any]], batch_size: int = 100) -> int:
        """
        Insert embeddings into the database in batches.
        """
        pass

    @abstractmethod
    def fetch_all_embeddings(
        self,
        model_name: str,
        detector_backend: str,
        aligned: bool,
        l2_normalized: bool,
        batch_size: int = 1000,
    ) -> List[Dict[str, Any]]:
        """
        Fetch all embeddings from the database in batches.
        """
        pass

    @abstractmethod
    def close(self) -> None:
        """
        Close the database connection.
        """
        pass

    def get_embeddings_index(
        self,
        model_name: str,
        detector_backend: str,
        aligned: bool,
        l2_normalized: bool,
    ) -> bytes:
        """
        Retrieve the embeddings index from the database.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not require storing embeddings index."
            " Because it handles indexing internally."
        )

    def search_by_vector(
        self,
        vector: List[float],
        model_name: str = "VGG-Face",
        detector_backend: str = "opencv",
        aligned: bool = True,
        l2_normalized: bool = False,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        ANN search using the main vector (embedding).
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not support ANN search natively."
        )

    def search_by_id(
        self,
        ids: Union[List[str], List[int]],
    ) -> List[Dict[str, Any]]:
        """
        Search records by their IDs.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement search_by_id method."
            " Because search by vector returns metadata already."
        )

    def fetch_embedding(
        self,
        identity_id: Union[str, int],
        model_name: str = "VGG-Face",
        detector_backend: str = "opencv",
        aligned: bool = True,
        l2_normalized: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """
        Fetch a single embedding record with its vector by its ID. Returns None if no
            record found for the given ID. Databases storing each criteria set in its own
            table, collection, index or node label require the criteria to locate the
            record, while databases storing everything in a single table may ignore them
            and return the criteria that the record was registered with.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement fetch_embedding method."
        )

    def link_verified_identities(
        self,
        clusters: List[List[str]],
        model_name: str = "VGG-Face",
        detector_backend: str = "opencv",
        aligned: bool = True,
        l2_normalized: bool = False,
        batch_size: int = 100,
    ) -> int:
        """
        Store relationships between records verified as the same person. Each cluster is
            the list of record ids matched to one face in a search.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not support storing relationships."
        )

    def upsert_embeddings_index(
        self,
        model_name: str,
        detector_backend: str,
        aligned: bool,
        l2_normalized: bool,
        index_data: bytes,
    ) -> None:
        """
        Insert or update the embeddings index in the database.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not require storing embeddings index."
            " Because it handles indexing internally."
        )

    def list_embeddings(
        self,
        filters: EmbeddingFilters,
        name_contains: Optional[str] = None,
        limit: Optional[int] = 50,
        offset: int = 0,
        name_exact: Optional[str] = None,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """
        List stored records, newest first, without their vectors or faces. Returns the
            total number of matching records and the requested page of them. A limit of
            None returns every matching record. name_contains is a substring of the image
            name; name_exact matches the whole name, case-sensitively.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement list_embeddings method."
        )

    def list_people_groups(
        self,
        filters: EmbeddingFilters,
        name_contains: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, int, List[Dict[str, Any]]]:
        """
        Group stored records by exact, case-sensitive image name. Returns the total number
            of people, the total number of their faces and the requested page of people.
            Each person has img_name, face_count, cover_id (their highest record id) and
            last_created_at. People are ordered by cover_id, newest first; limit and
            offset count people.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement list_people_groups method."
        )

    def delete_embeddings(
        self,
        ids: Optional[List[int]] = None,
        img_name: Optional[str] = None,
        filters: Optional[EmbeddingFilters] = None,
        max_id: Optional[int] = None,
    ) -> int:
        """
        Delete records either by their ids or by exact image name. Exactly one of them
            must be provided. Filters narrow the deletion further, and so does max_id,
            for deletion by name only: records with a higher id are kept. Returns the
            number of deleted records.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement delete_embeddings method."
        )

    def fetch_face(self, identity_id: int) -> Optional[Tuple[bytes, List[int]]]:
        """
        Fetch the stored face of a record as float32 bytes together with its shape.
            Returns None if no record found for the given ID.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement fetch_face method."
        )

    def get_index_info(
        self,
        model_name: str,
        detector_backend: str,
        aligned: bool,
        l2_normalized: bool,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve the serialized embeddings index with its last update time. Returns None
            if no index found for the given criteria.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement get_index_info method."
        )
