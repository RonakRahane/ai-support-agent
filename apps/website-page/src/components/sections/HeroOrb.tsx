import Image from "next/image";

export function HeroOrb() {
  return (
    <div className="hero-orb" aria-hidden>
      <div className="hero-orb-turn">
        <div className="hero-orb-body">
          <div className="hero-orb-blur">
            <div className="hero-orb-flow">
              <Image
                src="/hero-orb/orb-texture.png"
                alt=""
                fill
                sizes="120vw"
                className="object-cover"
              />
            </div>
            <div className="hero-orb-flow hero-orb-flow-back">
              <Image
                src="/hero-orb/orb-texture.png"
                alt=""
                fill
                sizes="120vw"
                className="object-cover"
              />
            </div>
          </div>
          <span className="hero-orb-rim" />
        </div>
        <div className="hero-orb-wave">
          <div className="hero-orb-swell">
            <Image
              src="/hero-orb/orb-wave.png"
              alt=""
              fill
              sizes="120vw"
              className="object-cover"
            />
          </div>
          <div className="hero-orb-swell hero-orb-swell-back">
            <Image
              src="/hero-orb/orb-wave.png"
              alt=""
              fill
              sizes="120vw"
              className="object-cover"
            />
          </div>
        </div>
      </div>
    </div>
  );
}
