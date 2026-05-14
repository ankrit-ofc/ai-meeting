export function Footer() {
  return (
    <footer className="w-full bg-black text-white border-t border-white/10">
      <div className="max-w-7xl mx-auto px-6 py-16 grid grid-cols-2 md:grid-cols-4 gap-8">
        <div className="col-span-2 md:col-span-1">
          <div className="text-2xl font-bold mb-3">Echo</div>
          <p className="text-sm text-gray-400">
            Your second brain for meetings, lectures, and podcasts.
          </p>
        </div>
        <div>
          <div className="text-sm font-semibold mb-4">Product</div>
          <ul className="space-y-2 text-sm text-gray-400">
            <li><a href="/app" className="hover:text-white transition">Open app</a></li>
            <li><a href="#" className="hover:text-white transition">How it works</a></li>
            <li><a href="#" className="hover:text-white transition">Pricing</a></li>
            <li><a href="#" className="hover:text-white transition">Changelog</a></li>
          </ul>
        </div>
        <div>
          <div className="text-sm font-semibold mb-4">Company</div>
          <ul className="space-y-2 text-sm text-gray-400">
            <li><a href="#" className="hover:text-white transition">About</a></li>
            <li><a href="#" className="hover:text-white transition">Blog</a></li>
            <li><a href="#" className="hover:text-white transition">Careers</a></li>
            <li><a href="#" className="hover:text-white transition">Contact</a></li>
          </ul>
        </div>
        <div>
          <div className="text-sm font-semibold mb-4">Legal</div>
          <ul className="space-y-2 text-sm text-gray-400">
            <li><a href="#" className="hover:text-white transition">Privacy</a></li>
            <li><a href="#" className="hover:text-white transition">Terms</a></li>
            <li><a href="#" className="hover:text-white transition">Security</a></li>
            <li><a href="#" className="hover:text-white transition">DPA</a></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10 py-6 text-center text-xs text-gray-500">
        © {new Date().getFullYear()} Echo. All rights reserved.
      </div>
    </footer>
  );
}
