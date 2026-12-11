const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
const when = new Intl.DateTimeFormat('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export const formatPrice = (decimal: string) => rupees.format(Number(decimal))
export const formatWhen = (iso: string) => when.format(new Date(iso))
