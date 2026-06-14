export function ErrorBlock({ message }: { message: string }) {
  return <p className="status-error">Error: {message}</p>;
}
