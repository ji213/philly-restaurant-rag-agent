"""
errors.py
Exceptions shared by the service layer.

Services raise these instead of returning placeholder values ([] or "Something
went wrong"), so main.py can tell a real failure apart from a legitimate empty
result and return an honest HTTP status code.
"""


class UpstreamServiceError(Exception):
    """An external dependency (OpenAI, Pinecone) failed or returned unusable data."""

    def __init__(self, service: str, message: str):
        super().__init__(message)
        # Short, user-safe name of the dependency, e.g. "OpenAI" or "Pinecone"
        self.service = service
