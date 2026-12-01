import DocumentWorkspace from "./components/DocumentWorkspace";
import Navbar from "./Navbar";

function App() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-100 via-purple-100 to-pink-100 flex justify-center items-start py-24 px-4">
      <Navbar />
      <DocumentWorkspace />
    </div>
  );
}

export default App;
