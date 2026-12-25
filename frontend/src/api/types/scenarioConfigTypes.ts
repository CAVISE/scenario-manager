export interface ConfigFile {
  key: string;
  title: string;
}

/** A simulator whose config files the backend builds from a saved scenario. */
export interface ConfigGenerator {
  key: string;
  title: string;
  files: ConfigFile[];
}

export interface DownloadedFile {
  name: string;
  content: Blob;
  /** Generators left out of an archive because the scenario does not fit them. */
  skipped: string[];
}
