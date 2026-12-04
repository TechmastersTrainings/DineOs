"use client";

import { motion, useReducedMotion } from "framer-motion";

export function BookFoldSection({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  const prefersReduced = useReducedMotion();

  if (prefersReduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <div style={{ perspective: "1800px" }} className={`overflow-x-clip ${className}`}>
      <motion.div
        initial={{
          opacity: 0.15,
          rotateX: -16,
          y: 36,
          scale: 0.98,
        }}
        whileInView={{
          opacity: 1,
          rotateX: 0,
          y: 0,
          scale: 1,
        }}
        viewport={{ once: true, amount: 0.16 }}
        transition={{
          duration: 0.75,
          ease: [0.22, 1, 0.36, 1],
        }}
        style={{
          transformOrigin: "50% 0%",
          transformStyle: "preserve-3d",
          willChange: "transform, opacity",
        }}
        className="relative"
      >
        {children}
      </motion.div>
    </div>
  );
}
