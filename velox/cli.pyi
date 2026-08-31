from typing import Any, Callable

class Velox:
    name: str
    version: str
    help: str
    def __init__(
        self,
        name: str = ...,
        version: str = ...,
        help: str = ...,
        about: str | None = ...,
        add_completion: bool = ...,
    ) -> None: ...
    def command(
        self, name: str | None = ..., help: str | None = ..., about: str | None = ...
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]: ...
    def run(self, argv: list[str] | None = ..., prog_name: str | None = ...) -> Any: ...

def main() -> None: ...
