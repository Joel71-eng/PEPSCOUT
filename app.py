"""Entry point for Hugging Face Spaces (Gradio SDK) and for ``python app.py``."""
import base64
import os
import tempfile

try:  # only exists on Hugging Face ZeroGPU Spaces; harmless elsewhere
    import spaces

    @spaces.GPU
    def _gpu_placeholder():
        return None
except ImportError:
    pass

from pepscout.app import build_interface, launch_kwargs

demo = build_interface()


def _logo_path():
    """Write the embedded logo to a temp file (a Space rejects binary files pushed as plain git)."""
    try:
        from pepscout.logo_data import LOGO_B64, LOGO_EXT

        path = os.path.join(tempfile.gettempdir(), "pepscout_logo" + LOGO_EXT)
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(LOGO_B64))
        return path
    except Exception:  # no logo module yet: Gradio's default icon is used
        return None


if __name__ == "__main__":
    demo.launch(favicon_path=_logo_path(), **launch_kwargs())
