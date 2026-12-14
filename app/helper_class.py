from pathlib import Path


class SingletonMeta(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]


class AOF(metaclass = SingletonMeta):

    def __init__(self, config) -> None:
        self.parent = config.dir
        self._dir = config.appenddirname
        self._file_name = config.appendfilename
        self._sync_freq = config.appendfsync
        self._is_enabled = config.appendonly
        self._seq = 1
        self._type = "i"
        self._file = f"{self._file_name}.{self._seq}.incr.aof"
        if self._is_enabled == "yes":
            self.create_aof_file()

    def enable_aof(self):
        self._is_enabled = "yes"

    def disable_aof(self):
        self._is_enabled = "no"

    def create_aof_file(self):
        file_path = Path(f"{self.parent}/{self._dir}/{self._file}")
        print(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.touch(exist_ok=True)

        # create manifest
        manifest_file_path = Path(f"{self.parent}/{self._dir}/{self._file_name}.manifest")
        file_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_file_path.write_text(f"file {self._file} seq {self._seq} type {self._type}", encoding="utf-8")

    def get_file_from_manifest(self):
        manifest = Path(f"{self.parent}/{self._dir}/{self._file_name}.manifest")
        lines = manifest.read_text(encoding="utf-8").split(" ")
        return lines[1]

    def append_cmd(self, cmd_entry):
        if self._sync_freq == "always":
            filename = self.get_file_from_manifest()
            with open( Path(f"{self.parent}/{self._dir}/{filename}"), mode="ab") as f:
                f.write(cmd_entry)
