import { PageHero } from '../components/sections/PageHero';
import { Button } from '../components/ui';
import { CtaSection } from './home/CtaSection';
import { HowItWorksSection } from './home/HowItWorksSection';
import './home/home.css';
import './public.css';

export function HowItWorksPage() {
  return (
    <>
      <PageHero
        badge="How it works"
        title="How UGENTIX works"
        description="UGENTIX works in four steps: point it at an application, let the agents explore it, collect what they find, and read the report."
        actions={<><Button to="/signup" size="lg">Get Started</Button><Button to="/product" size="lg" variant="secondary">See the Product</Button></>}
      />
      <HowItWorksSection />
      <CtaSection />
    </>
  );
}
