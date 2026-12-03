/** @component LoadingState — Consistent data-fetching spinner placeholder. */
import React from "react";
import { Loader2 } from "lucide-react";

export default function LoadingState({ message = "Loading live utility records..." }) {
  return (
    <div className="bg-white border border-slate-300 rounded p-8 flex flex-col items-center justify-center gap-3 text-slate-600">
      <Loader2 className="w-7 h-7 animate-spin text-[#0284C7]" />
      <p className="text-sm font-medium">{message}</p>
    </div>
  );
}
