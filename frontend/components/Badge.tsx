export function Badge({ label, cls, title }: { label: string; cls: string; title?: string }) {
  return (
    <span className={`badge ${cls}`} title={title}>
      {label}
    </span>
  );
}
