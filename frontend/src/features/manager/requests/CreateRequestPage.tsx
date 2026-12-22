import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Plus, Trash2 } from 'lucide-react';
import { requestsApi } from '@/features/manager/api/requestsApi';
import type { SkillCreatePayload } from '@/features/manager/api/requestsApi';
import { ApiError } from '@/lib/api/client';
import { PageHeader } from '@/components/ui/PageHeader';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';

export function CreateRequestPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const structuresQuery = useQuery({
    queryKey: ['structures'],
    queryFn: () => requestsApi.listStructures(),
  });

  const [structureId, setStructureId] = useState('');
  const [title, setTitle] = useState('');
  const [numberOfPositions, setNumberOfPositions] = useState(1);
  const [contractType, setContractType] = useState('CDI');
  const [urgency, setUrgency] = useState('MEDIUM');
  const [reason, setReason] = useState('NEW_NEED');
  const [desiredStartDate, setDesiredStartDate] = useState('');
  const [needSummary, setNeedSummary] = useState('');
  const [responsibilities, setResponsibilities] = useState('');
  const [experienceLevel, setExperienceLevel] = useState('');
  const [requiredEducation, setRequiredEducation] = useState('');
  const [skills, setSkills] = useState<SkillCreatePayload[]>([
    {
      name: '',
      family: 'TECHNICAL',
      category: 'MUST_HAVE',
      needed_day_one: true,
      learnable_after_hiring: false,
      internal_training: false,
    },
  ]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: async (submitImmediately: boolean) => {
      const cleanedSkills = skills.filter((s) => s.name.trim().length > 0);
      const created = await requestsApi.createRequest({
        structure_id: structureId,
        title: title.trim(),
        number_of_positions: numberOfPositions,
        contract_type: contractType || null,
        urgency: urgency || null,
        reason: reason || null,
        desired_start_date: desiredStartDate || null,
        need_summary: needSummary.trim() || null,
        responsibilities: responsibilities.trim() || null,
        experience_level: experienceLevel.trim() || null,
        required_education: requiredEducation.trim() || null,
        skills: cleanedSkills,
      });

      if (submitImmediately) {
        return requestsApi.submitRequest(created.id);
      }
      return created;
    },
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ['requests'] });
      navigate(`/requests/${created.id}`);
    },
    onError: (err) => {
      if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Failed to save recruitment request.');
      }
    },
  });

  const handleAddSkillRow = () => {
    setSkills((prev) => [
      ...prev,
      {
        name: '',
        family: 'TECHNICAL',
        category: 'MUST_HAVE',
        needed_day_one: true,
        learnable_after_hiring: false,
        internal_training: false,
      },
    ]);
  };

  const handleRemoveSkillRow = (index: number) => {
    setSkills((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSkillChange = (index: number, patch: Partial<SkillCreatePayload>) => {
    setSkills((prev) =>
      prev.map((item, idx) => (idx === index ? { ...item, ...patch } : item)),
    );
  };

  const handleFormSubmit = (event: FormEvent, submitImmediately: boolean) => {
    event.preventDefault();
    setErrorMsg(null);

    if (!structureId) {
      setErrorMsg('Please select a structure / department.');
      return;
    }
    if (!title.trim()) {
      setErrorMsg('Please enter a role title.');
      return;
    }

    createMutation.mutate(submitImmediately);
  };

  const structures = structuresQuery.data?.items ?? [];

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="New Recruitment Request"
        subtitle="Define the position, context, and required skills. You can save as a draft or submit directly to HR."
        backLink={
          <Link
            to="/requests"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--doxa-text-secondary)] hover:text-[var(--doxa-text-primary)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to requests
          </Link>
        }
      />

      <form onSubmit={(e) => handleFormSubmit(e, false)} className="space-y-6">
        <Card className="space-y-4">
          <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
            1. Position Details
          </h2>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Role Title *
              </label>
              <input
                type="text"
                required
                placeholder="e.g. Senior Backend Engineer"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Structure / Department *
              </label>
              <select
                required
                value={structureId}
                onChange={(e) => setStructureId(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] bg-white px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              >
                <option value="">Select structure...</option>
                {structures.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Number of Positions *
              </label>
              <input
                type="number"
                min={1}
                max={1000}
                value={numberOfPositions}
                onChange={(e) => setNumberOfPositions(Math.max(1, Number(e.target.value) || 1))}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Contract Type
              </label>
              <select
                value={contractType}
                onChange={(e) => setContractType(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] bg-white px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              >
                <option value="CDI">CDI</option>
                <option value="CDD">CDD</option>
                <option value="INTERNSHIP">Internship</option>
                <option value="FREELANCE">Freelance</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Urgency
              </label>
              <select
                value={urgency}
                onChange={(e) => setUrgency(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] bg-white px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              >
                <option value="LOW">Low</option>
                <option value="MEDIUM">Medium</option>
                <option value="HIGH">High</option>
                <option value="CRITICAL">Critical</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Reason
              </label>
              <select
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] bg-white px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              >
                <option value="NEW_NEED">New Need / Growth</option>
                <option value="REPLACEMENT">Replacement</option>
                <option value="PROJECT">Specific Project</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Desired Start Date
              </label>
              <input
                type="date"
                value={desiredStartDate}
                onChange={(e) => setDesiredStartDate(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Experience Level
              </label>
              <input
                type="text"
                placeholder="e.g. 3-5 years"
                value={experienceLevel}
                onChange={(e) => setExperienceLevel(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Required Education
              </label>
              <input
                type="text"
                placeholder="e.g. Master in Computer Science"
                value={requiredEducation}
                onChange={(e) => setRequiredEducation(e.target.value)}
                className="mt-1.5 h-10 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] px-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Need Summary
              </label>
              <textarea
                rows={2}
                placeholder="Why is this recruitment needed?"
                value={needSummary}
                onChange={(e) => setNeedSummary(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] p-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-[var(--doxa-text-primary)]">
                Responsibilities
              </label>
              <textarea
                rows={3}
                placeholder="Key missions and daily responsibilities..."
                value={responsibilities}
                onChange={(e) => setResponsibilities(e.target.value)}
                className="mt-1.5 w-full rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border)] p-3 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
              />
            </div>
          </div>
        </Card>

        {/* Skills Builder */}
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-[var(--doxa-text-primary)]">
                2. Expected Skills
              </h2>
              <p className="text-xs text-[var(--doxa-text-secondary)]">
                Classify each skill as Must-have, Learnable after hiring, or Nice-to-have.
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={handleAddSkillRow}>
              <Plus className="h-3.5 w-3.5" />
              Add Skill
            </Button>
          </div>

          <div className="space-y-3">
            {skills.map((skill, idx) => (
              <div
                key={idx}
                className="grid items-end gap-3 rounded-[var(--doxa-radius-md)] border border-[var(--doxa-border-subtle)] bg-[var(--doxa-surface-muted)] p-3.5 sm:grid-cols-12"
              >
                <div className="sm:col-span-5">
                  <label className="block text-[11px] font-semibold text-[var(--doxa-text-secondary)]">
                    Skill Name
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Python / FastAPI"
                    value={skill.name}
                    onChange={(e) => handleSkillChange(idx, { name: e.target.value })}
                    className="mt-1 h-9 w-full rounded-[var(--doxa-radius-sm)] border border-[var(--doxa-border)] bg-white px-2.5 text-sm outline-none focus:border-[var(--doxa-focus-green)]"
                  />
                </div>

                <div className="sm:col-span-3">
                  <label className="block text-[11px] font-semibold text-[var(--doxa-text-secondary)]">
                    Family
                  </label>
                  <select
                    value={skill.family}
                    onChange={(e) => handleSkillChange(idx, { family: e.target.value })}
                    className="mt-1 h-9 w-full rounded-[var(--doxa-radius-sm)] border border-[var(--doxa-border)] bg-white px-2 text-sm outline-none"
                  >
                    <option value="TECHNICAL">Technical</option>
                    <option value="BEHAVIORAL">Behavioral</option>
                    <option value="DOMAIN">Domain</option>
                    <option value="LANGUAGE">Language</option>
                  </select>
                </div>

                <div className="sm:col-span-3">
                  <label className="block text-[11px] font-semibold text-[var(--doxa-text-secondary)]">
                    Category
                  </label>
                  <select
                    value={skill.category}
                    onChange={(e) => {
                      const cat = e.target.value;
                      handleSkillChange(idx, {
                        category: cat,
                        needed_day_one: cat === 'MUST_HAVE',
                        learnable_after_hiring: cat === 'LEARNABLE',
                      });
                    }}
                    className="mt-1 h-9 w-full rounded-[var(--doxa-radius-sm)] border border-[var(--doxa-border)] bg-white px-2 text-sm outline-none"
                  >
                    <option value="MUST_HAVE">Must-have</option>
                    <option value="LEARNABLE">Learnable</option>
                    <option value="NICE_TO_HAVE">Nice-to-have</option>
                  </select>
                </div>

                <div className="flex justify-end sm:col-span-1">
                  {skills.length > 1 && (
                    <button
                      type="button"
                      onClick={() => handleRemoveSkillRow(idx)}
                      className="cursor-pointer rounded p-2 text-[var(--doxa-text-muted)] hover:bg-red-50 hover:text-[var(--doxa-error)]"
                      aria-label="Remove skill"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>

        {errorMsg && (
          <div className="rounded-[var(--doxa-radius-md)] border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {errorMsg}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-end gap-3">
          <Button variant="outline" onClick={() => navigate('/requests')}>
            Cancel
          </Button>
          <Button
            type="submit"
            variant="secondary"
            disabled={createMutation.isPending}
          >
            Save as Draft
          </Button>
          <Button
            type="button"
            disabled={createMutation.isPending}
            onClick={(e) => handleFormSubmit(e as unknown as FormEvent, true)}
          >
            Save & Submit to HR
          </Button>
        </div>
      </form>
    </div>
  );
}
