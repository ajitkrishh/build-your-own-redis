from pathlib import Path


class SingletonMeta(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]


class AOF(metaclass = SingletonMeta):

    def __init__(self, config) -> None:
        self.parent = Path(config.dir)
        self._dir = self.parent/config.appenddirname
        self._file_name = config.appendfilename
        self._sync_freq = config.appendfsync
        self._is_enabled = config.appendonly
        self._seq = 1
        self._type = "i"
        self._file = f"{self._file_name}.{self._seq}.incr.aof"
        if self._is_enabled == "yes" and not self._dir.exists():
            self.create_aof_file()

    def enable_aof(self):
        self._is_enabled = "yes"

    def disable_aof(self):
        self._is_enabled = "no"

    def create_aof_file(self):
        file_path = self._dir/self._file
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.touch(exist_ok=True)

        # create manifest
        manifest_file_path = self._dir/f"{self._file_name}.manifest"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_file_path.write_text(f"file {self._file} seq {self._seq} type {self._type}", encoding="utf-8")

    def get_file_from_manifest(self, type = "i"):
        manifest = self._dir/f"{self._file_name}.manifest"
        lines = manifest.read_text(encoding="utf-8").splitlines()
        for line in lines:
            data = line.split()
            if data[-1] == type and data[-3] == str(self._seq):
                file_path = self._dir/data[1]
                return file_path

    def append_cmd(self, cmd_entry):
        if self._sync_freq == "always":
            filename = self.get_file_from_manifest()
            if filename:
                with open( filename , mode="ab") as f:
                    f.write(cmd_entry)
            else:
                print("file not found")
