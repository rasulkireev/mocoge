import structlog


def get_mocoge_logger(name):
    """This will add a `mocoge` prefix to logger for easy configuration."""

    return structlog.get_logger(
        f"mocoge.{name}",
        project="mocoge"
    )
