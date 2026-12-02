function Navbar() {
  return (
    <nav className="fixed top-0 left-0 w-full bg-paper/80 backdrop-blur-md border-b border-line z-50">
      <div className="max-w-5xl mx-auto px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className="inline-flex items-center justify-center whitespace-nowrap size-9 rounded-lg bg-ink text-paper font-serif font-bold text-base"
          >
            [<span className="text-accent">1</span>]
          </span>
          <span className="text-xl font-bold tracking-tight text-ink">Citewell</span>
        </div>
        <p className="hidden sm:block text-sm text-ink/85 italic font-serif">
          Every answer, with its receipt.
        </p>
      </div>
    </nav>
  );
}

export default Navbar;
