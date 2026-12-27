import type { Score } from '../api/types'
import { SCORE_FACTORS, experienceNote, factorValue, skillBreakdown } from '../lib/scoring'
import { MatchedSkill, MissingSkill, ScoreBar, SkillGroup } from './ui'

/** The eight factor scores, then the skills the resume did and did not show. */
export function ScoreBreakdown({ score }: { score: Score }) {
  const skills = skillBreakdown(score.explanation)
  const experience = experienceNote(score.explanation)
  return (
    <div className="mt-4 space-y-6 border-t border-rule pt-4">
      <ul className="space-y-4">
        {SCORE_FACTORS.map((factor) => (
          <li key={factor.key}>
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <span className="font-medium">{factor.label}</span>
              <span className="text-sm text-muted">{factor.hint}</span>
            </div>
            <ScoreBar value={factorValue(score, factor.key)} label={factor.label} />
          </li>
        ))}
      </ul>
      {experience ? <p className="text-sm">{experience}</p> : null}
      {skills ? (
        <div className="space-y-4">
          <SkillGroup label="Required skills found">
            {skills.matchedRequired.length > 0 ? (
              skills.matchedRequired.map((name) => <MatchedSkill key={name} name={name} />)
            ) : (
              <span className="text-sm text-muted">None</span>
            )}
          </SkillGroup>
          {skills.matchedPreferred.length > 0 ? (
            <SkillGroup label="Preferred skills found">
              {skills.matchedPreferred.map((name) => (
                <MatchedSkill key={name} name={name} />
              ))}
            </SkillGroup>
          ) : null}
          <SkillGroup label="Required skills not found">
            {skills.missingRequired.length > 0 ? (
              skills.missingRequired.map((name) => <MissingSkill key={name} name={name} />)
            ) : (
              <span className="text-sm text-muted">Your resume covers every required skill.</span>
            )}
          </SkillGroup>
        </div>
      ) : null}
    </div>
  )
}
