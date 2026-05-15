import inspect
import importlib
import pkgutil
import re
from diator.requests import RequestMap

def camel_to_snake(name: str) -> str:
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()

def build_request_map() -> RequestMap:
    request_map = RequestMap()
    root_pkg = importlib.import_module("src.application")

    for _, domain_name, is_pkg in pkgutil.iter_modules(root_pkg.__path__):
        # Skip files/modules that are not service domains
        if not is_pkg:  
            continue
        # skip known config modules
        if domain_name in {"di_container", "common", "__pycache__"}:
            continue

        domain_pkg = f"src.application.{domain_name}"
        for kind in ("commands", "queries","command","query"):
            try:
                kind_pkg = importlib.import_module(f"{domain_pkg}.{kind}")
            except ModuleNotFoundError:
                continue

            for _, module_name, _ in pkgutil.walk_packages(kind_pkg.__path__, kind_pkg.__name__ + "."):
                module = importlib.import_module(module_name)
                for _, cls in inspect.getmembers(module, inspect.isclass):
                    if cls.__name__.endswith("Handler"):
                        request_name = cls.__name__[:-7]
                        file_name = camel_to_snake(request_name)
                        try:
                            req_mod = importlib.import_module(f"{domain_pkg}.{kind}.{file_name}")
                        except ModuleNotFoundError:
                            # print(f"[WARN] Could not import request module: {domain_pkg}.{kind}.{file_name}")
                            continue

                        for _, req_cls in inspect.getmembers(req_mod, inspect.isclass):
                            if req_cls.__name__ == request_name:
                                # print(f"[INFO] Binding {req_cls.__name__} → {cls.__name__}")
                                request_map.bind(req_cls, cls)
                                break

    # print(f"[INFO] Final request map: {request_map._request_map}")
    return request_map
