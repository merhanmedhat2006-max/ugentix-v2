import { AgentsSection } from './home/AgentsSection';
import { CtaSection } from './home/CtaSection';
import { FeaturesSection } from './home/FeaturesSection';
import { HeroSection } from './home/HeroSection';
import { HowItWorksSection } from './home/HowItWorksSection';
import { WhatIsSection } from './home/WhatIsSection';
import { WhySection } from './home/WhySection';

export function HomePage() {
  return (
    <>
      <HeroSection />
      <WhatIsSection />
      <AgentsSection />
      <HowItWorksSection />
      <FeaturesSection />
      <WhySection />
      <CtaSection />
    </>
  );
}
