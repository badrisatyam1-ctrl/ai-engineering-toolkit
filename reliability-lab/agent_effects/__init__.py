"""Local correctness contracts for trusted, disposable tool adapters."""
from .contract import Adapter, Case, Factory, OperationConflict, Step, run_contract

__version__ = "0.1.0"
__all__ = ["Adapter", "Case", "Factory", "OperationConflict", "Step", "run_contract", "__version__"]
