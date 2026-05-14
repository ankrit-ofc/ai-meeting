import { HeroSection } from "@/components/ui/hero-odyssey";
import { Footer } from "@/components/Footer";

export default function LandingPage() {
  return (
    <div className="flex flex-col w-full min-h-screen">
      <HeroSection />
      <Footer />
    </div>
  );
}
