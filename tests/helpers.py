"""Helpers shared by the tests."""


def failing_writer(store, file_name, failures=1, partial=False):
    """Return a stand-in for DataStore._write_csv that fails for one file.

    The first `failures` attempts to write file_name raise OSError, the
    way a full disk or a locked file would. With partial=True, some data
    is written before the error. Other writes use the real method.
    """
    real_write = store._write_csv
    remaining = [failures]

    def write(path, *args):
        if path.name in (file_name, f"{file_name}.tmp") and remaining[0] > 0:
            remaining[0] -= 1
            if partial:
                path.write_text("partial CSV", encoding="utf-8")
            raise OSError("No space left on device")
        return real_write(path, *args)

    return write
