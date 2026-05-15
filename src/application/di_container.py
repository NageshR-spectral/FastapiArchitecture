import inspect
from typing import Any, Type
from diator.container.di import DIContainer

class SimpleContainer(DIContainer):
    def __init__(self, **providers):
        """
        providers: dict where keys = constructor parameter names, 
                   values = provider objects (callable) that create the dependency.
        """
        self._providers = providers

    async def resolve(self, handler_type: Type[Any]) -> Any:
        # If handler_type is already an instance, return it
        if not inspect.isclass(handler_type):
            return handler_type
        
        # Inspect the constructor of the handler
        sig = inspect.signature(handler_type.__init__)
        params = list(sig.parameters.values())[1:]  # skip ‘self’
        
        kwargs = {}
        for p in params:
            key = p.name
            if key in self._providers:
                provider = self._providers[key]
                kwargs[key] = provider

            else:
                raise RuntimeError(
                    f"Cannot resolve constructor parameter '{key}' for {handler_type.__name__}"
                )
        
        return handler_type(**kwargs)


