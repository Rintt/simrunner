class SimRunnerError(Exception):
    """Base class for errors the API turns into HTTP responses."""


class NotFound(SimRunnerError):
    pass


class StorageUnavailable(SimRunnerError):
    pass
