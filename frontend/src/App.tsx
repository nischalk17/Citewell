import DocumentWorkspace from "./components/DocumentWorkspace";
import Navbar from "./Navbar";

function App() {
  return (
    <div className="min-h-screen bg-paper text-ink flex justify-center items-start pt-28 pb-16 px-4">
      <Navbar />
      <DocumentWorkspace />
    </div>
  );
}

export default App;
