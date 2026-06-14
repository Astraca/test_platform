export function Empty({ message = "No data" }: { message?: string }) {
  return <p className="muted">{message}</p>;
}
