from uuid import UUID

from backend.common.db import get_connection
from backend.common.deadline import Deadline

class GenerationServiceError(Exception):

    def __init__(
        self,
        status_code: int,
        message: str,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.message = message

def get_search_history(
    user_id: UUID,
    search_id: UUID,
    deadline: Deadline | None = None,
) -> dict:

    with get_connection(deadline=deadline) as conn:
        user = conn.execute(
            """
            SELECT role
            FROM users
            WHERE user_id = %s
            """,
            (user_id,),
        ).fetchone()

        if user is None or user["role"] not in (
            "OPERATOR",
            "ADMIN",
        ):
            raise GenerationServiceError(
                status_code=403,
                message="Generation permission denied",
            )

        history = conn.execute(
            """
            SELECT 
                search_id,
                user_id,
                query,
                search_type,
                results
            FROM search_histories
            WHERE search_id = %s 
                AND user_id = %s
            """,
            (search_id, user_id),
        ).fetchone()

        if history is None:
            raise GenerationServiceError(
                status_code=404,
                message="Search history not found",
            )

    return history
