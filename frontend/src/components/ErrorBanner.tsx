export default function ErrorBanner({ message }: { message: string }) {
  if (!message) return null;
  return (
    <div role="alert" className="p-3 rounded-lg bg-bad-bg text-bad-fg border border-bad-fg/30">
      {message}
    </div>
  );
}
