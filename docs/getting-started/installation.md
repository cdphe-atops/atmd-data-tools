# Installation

`atmd-data-tools` requires **Python 3.11 or newer** and installs `pandas` and `pyarrow` automatically.

=== "pip"

    ```bash
    pip install atmd-data-tools
    ```

=== "pixi"

    ```bash
    pixi add --pypi atmd-data-tools
    ```

## Verify Your Installation

```python
import atmd_data_tools as atmd

print(atmd.__version__)
```

Next, run the one-time [Setup & Credentials](setup.md) step.
