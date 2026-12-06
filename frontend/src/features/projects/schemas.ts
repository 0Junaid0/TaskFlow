import { z } from "zod";

export const projectFormSchema = z
  .object({
    name: z.string().min(1, "Project name is required.").max(160),
    key: z.string().max(16).optional().default(""),
    description: z.string().max(4000).optional().default(""),
    status: z.enum(["planning", "active", "on_hold", "completed", "archived"]).default("planning"),
    priority: z.enum(["low", "medium", "high", "urgent"]).default("medium"),
    manager_id: z.string().optional().default(""),
    start_date: z.string().optional().default(""),
    deadline: z.string().optional().default(""),
    progress: z.coerce.number().min(0).max(100).optional().default(0),
  })
  .refine(
    (v) => !v.start_date || !v.deadline || v.deadline >= v.start_date,
    { message: "Deadline cannot be earlier than start date.", path: ["deadline"] }
  );

export type ProjectFormValues = z.infer<typeof projectFormSchema>;
