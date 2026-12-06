import { z } from "zod";

export const createWorkspaceSchema = z.object({
  name: z.string().min(1, "Workspace name is required.").max(120),
  description: z.string().max(1000).optional().default(""),
});

export const updateWorkspaceSchema = z.object({
  name: z.string().min(1, "Workspace name is required.").max(120),
  description: z.string().max(1000).optional().default(""),
  timezone: z.string().max(64).optional().default("UTC"),
  allow_guest_comments: z.boolean().optional().default(true),
});

export const inviteMemberSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  role: z.enum(["owner", "admin", "project_manager", "member", "guest"]),
});

export type CreateWorkspaceValues = z.infer<typeof createWorkspaceSchema>;
export type UpdateWorkspaceValues = z.infer<typeof updateWorkspaceSchema>;
export type InviteMemberValues = z.infer<typeof inviteMemberSchema>;
