export default function ErrorBanner({ message }: { message: string }) {
  if (!message) return null;
  return (
    <div role="alert" className="p-3 rounded bg-red-50 border border-red-300 text-red-800">
      {message}
    </div>
  );
}
