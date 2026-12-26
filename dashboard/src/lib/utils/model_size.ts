/**
 * The memory a model takes when it runs, in GB. Less than its download when part of it
 * stays on disk (Qwen4's n-gram table). 0 when unknown.
 */
export function modelMemoryGB(model: {
  storage_size_megabytes?: number;
  memory_size_megabytes?: number;
}): number {
  return (
    (model.memory_size_megabytes || model.storage_size_megabytes || 0) / 1024
  );
}
