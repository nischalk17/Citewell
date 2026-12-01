function Navbar() {
  return (
    <nav className="fixed top-0 left-0 w-full bg-white/30 backdrop-blur-md shadow-md z-50">
      <div className="max-w-7xl mx-auto px-6 py-4 flex flex-col md:flex-row items-center justify-between">
        <div className="text-blue-700 text-2xl font-bold tracking-wide">Citewell</div>
        <div className="text-blue-500 font-medium text-sm md:text-base">
          Ask questions, summarize, and translate your documents.
        </div>
      </div>
    </nav>
  );
}

export default Navbar;
