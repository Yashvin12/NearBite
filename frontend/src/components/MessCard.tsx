"use client";

import { PopularMessCard } from "@/components/PopularMessCard";
import type { RankedMess } from "@/types/nearbite";

interface MessCardProps {
  mess: RankedMess;
  isCompared?: boolean;
  onToggleCompare?: (id: string) => void;
}

export function MessCard({ mess, isCompared = false, onToggleCompare }: MessCardProps) {
  return (
    <PopularMessCard
      mess={mess}
      isCompared={isCompared}
      onToggleCompare={onToggleCompare}
    />
  );
}
