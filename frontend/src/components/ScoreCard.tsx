import { AlertTriangle, Award } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";

interface ScoreCardProps {
  officialScore: number | null;
  maxScore?: number;
  scoreSpread?: number | null;
  hasDivergence?: boolean;
  divergenceReasons?: string[];
}

export function ScoreCard({
  officialScore,
  maxScore = 20,
  scoreSpread,
  hasDivergence = false,
  divergenceReasons = [],
}: ScoreCardProps) {
  return (
    <Card className="border-slate-200">
      <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-900 text-white">
            <Award className="h-5 w-5" />
          </div>
          <div>
            <p className="text-xs font-medium text-slate-500">
              Score officiel (calcul déterministe Backend)
            </p>
            <p className="text-xl font-bold text-slate-900">
              {officialScore !== null ? `${officialScore.toFixed(1)} / ${maxScore}` : "Non évalué"}
            </p>
          </div>
        </div>

        <div className="flex flex-col items-start gap-1 sm:items-end">
          {hasDivergence ? (
            <Badge variant="outline" className="gap-1 border-amber-300 bg-amber-100 text-amber-900">
              <AlertTriangle className="h-3 w-3" />
              Divergence détectée{scoreSpread != null ? ` (écart ${scoreSpread.toFixed(1)})` : ""}
            </Badge>
          ) : (
            <Badge variant="outline" className="border-emerald-200 bg-emerald-50 text-emerald-800">
              Avis alignés
            </Badge>
          )}
          {divergenceReasons.length > 0 && (
            <p className="text-xs text-amber-800">{divergenceReasons.join(" · ")}</p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
