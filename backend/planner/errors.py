class PlanError(Exception):
    """A problem worth explaining to the user."""

    status = 422


class UpstreamError(PlanError):
    status = 502
