import request from '@/utils/request'

export type Region = 'mainland' | 'hongkong'
export type EntityStatus = 'active' | 'disabled'

/** 香港公司注册资料 PDF 导入的补充信息（13 项）+ 原件指纹。 */
export interface CompanyPdfExtra {
  br_certificate_no?: string | null
  br_valid_from?: string | null
  br_valid_until?: string | null
  br_fee_hkd?: string | null
  share_count?: string | null
  paid_up_capital?: string | null
  company_secretary?: string | null
  secretary_br_no?: string | null
  tcsp_licence_no?: string | null
  legal_status?: string | null
  nnc1_sign_date?: string | null
  contact_email?: string | null
  contact_phone?: string | null
  source_doc_sha256?: string | null
}

export interface Company extends CompanyPdfExtra {
  id: number
  company_name: string
  short_name?: string | null
  company_name_en?: string | null
  region: Region
  entity_type?: string | null
  credit_code?: string | null
  registered_address?: string | null
  legal_rep?: string | null
  established_date?: string | null
  registered_capital?: string | number | null
  currency?: string | null
  business_scope?: string | null
  tax_type?: string | null
  bank_name?: string | null
  status: EntityStatus
  remark?: string | null
  source_doc_imported_at?: string | null
  created_at: string
  updated_at: string
}

export interface CompanyPayload extends CompanyPdfExtra {
  company_name: string
  short_name?: string | null
  company_name_en?: string | null
  region: Region
  entity_type?: string | null
  credit_code?: string | null
  registered_address?: string | null
  legal_rep?: string | null
  established_date?: string | null
  registered_capital?: string | number | null
  currency?: string | null
  business_scope?: string | null
  tax_type?: string | null
  bank_name?: string | null
  status?: EntityStatus
  remark?: string | null
}

/** upsert 返回值：action 标明本次是新建还是按注册编号更新。 */
export interface CompanyUpsertResult extends Company {
  action: 'created' | 'updated'
}

export const REGION_LABELS: Record<Region, string> = {
  mainland: '中国大陆',
  hongkong: '中国香港',
}

/** 注册地区侧边栏计数：按全量数据统计，不受列表 limit / 筛选影响。 */
export interface RegionCounts {
  total: number
  [region: string]: number
}

export const getRegionCounts = () =>
  request.get<never, RegionCounts>('/companies/region-counts')

export const listCompanies = (params?: {
  skip?: number
  limit?: number
  region?: Region
  keyword?: string
}) => request.get<never, Company[]>('/companies', { params })

export const createCompany = (data: CompanyPayload) =>
  request.post<never, Company>('/companies', data)

/** PDF 导入专用：按 credit_code 业务键存在则更新、不存在则新建。 */
export const upsertCompany = (data: CompanyPayload) =>
  request.post<never, CompanyUpsertResult>('/companies/upsert', data)

export const updateCompany = (id: number, data: Partial<CompanyPayload>) =>
  request.patch<never, Company>(`/companies/${id}`, data)

export const deleteCompany = (id: number) => request.delete(`/companies/${id}`)
