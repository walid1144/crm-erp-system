import React, { useState, useEffect } from 'react';
import { createPayment, fetchAccountJournals, seedJournals, fetchAccounts } from '../api';

export default function InvoiceDetails({ invoice, contact, onClose, token }) {
    const [showPaymentModal, setShowPaymentModal] = useState(false);
    const [submitting, setSubmitting] = useState(false); // New state
    const [journals, setJournals] = useState([]);
    const [accounts, setAccounts] = useState([]);
    const [paymentData, setPaymentData] = useState({
        amount: 0,
        journal_id: '',
        date: new Date().toISOString().split('T')[0]
    });

    useEffect(() => {
        if (showPaymentModal && token) {
            const loadData = async () => {
                try {
                    // Fetch accounts for mapping
                    console.log("Fetching accounts and journals...");
                    const [accData, journalData] = await Promise.all([
                        fetchAccounts(token).catch(e => {
                            console.warn("Failed to fetch accounts:", e);
                            return [];
                        }),
                        fetchAccountJournals(token)
                    ]);

                    setAccounts(accData || []);
                    let data = journalData;

                    // Self-Healing
                    if (data.length === 0) {
                        console.log("No journals found. Attempting to seed defaults...");
                        await seedJournals(token);
                        data = await fetchAccountJournals(token);
                    }

                    const paymentJournals = data.filter(j => ['bank', 'cash'].includes(j.journal_type));
                    setJournals(paymentJournals);

                    const defaultJournal = paymentJournals[0];

                    // Determine amount due
                    let amountDue = invoice.amount_residual;
                    if (amountDue === undefined || amountDue === null) {
                        amountDue = invoice.status === 'paid' ? 0 : invoice.total_amount;
                    }

                    setPaymentData(prev => ({
                        ...prev,
                        amount: Number(amountDue).toFixed(2),
                        journal_id: defaultJournal ? defaultJournal.id : ''
                    }));
                } catch (err) {
                    console.error("Failed to load payment data", err);
                }
            };
            loadData();
        }
    }, [showPaymentModal, token, invoice]);

    const getJournalLabel = (journal) => {
        // 1. Try to find linked account
        if (journal.default_debit_account_id) {
            const acc = accounts.find(a => a.id === journal.default_debit_account_id);
            if (acc) return `${acc.name} (${acc.currency || 'EGP'})`;
        }

        // 2. Fallback based on known codes (Legacy support)
        if (journal.code === 'BNK' || journal.code === 'BNK1') return "Bank - EGP";
        if (journal.code === 'CSH' || journal.code === 'CSH1') return "Cash on Hand";

        // 3. Fallback to journal name
        return journal.name;
    };

    const [statusMsg, setStatusMsg] = useState(null); // New state for inline feedback

    // ... (inside handlePaymentSubmit)
    const handlePaymentSubmit = async (e) => {
        e.preventDefault();
        if (submitting) return;
        setSubmitting(true);
        setStatusMsg(null); // Clear previous messages
        try {
            // Determine if this is a vendor bill or customer invoice
            const isVendorBill = invoice.move_type === 'in_invoice';

            await createPayment(token, {
                date: paymentData.date,
                amount: parseFloat(paymentData.amount),
                payment_type: isVendorBill ? 'outbound' : 'inbound',
                partner_type: isVendorBill ? 'supplier' : 'customer',
                partner_id: invoice.contact_id,
                payment_method: 'manual',
                journal_id: paymentData.journal_id,
                invoice_id: invoice.id,
                memo: `Payment for ${isVendorBill ? 'Bill' : 'Invoice'} ${invoice.id.slice(0, 8)}`
            });
            setStatusMsg({ type: 'success', text: "Payment Registered Successfully!" });
            setTimeout(() => {
                setShowPaymentModal(false);
                onClose();
            }, 1000);
        } catch (err) {
            console.error("Payment Error:", err);
            setStatusMsg({ type: 'error', text: "Payment Failed: " + err.message });
        } finally {
            setSubmitting(false);
        }
    };

    if (!invoice) return null;

    return (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4 backdrop-blur-sm">
            <div className="bg-white w-full max-w-3xl rounded-2xl shadow-2xl flex flex-col max-h-[90vh]">
                <div className="p-6 border-b border-slate-100 flex justify-between items-center bg-slate-50 rounded-t-2xl">
                    <div>
                        <h3 className="text-xl font-bold text-slate-900">Invoice #{invoice.id.slice(0, 8)}</h3>
                        <p className="text-sm text-slate-500">{contact?.name || 'Unknown Client'}</p>
                    </div>
                    <button onClick={onClose} className="text-slate-400 hover:text-slate-600 transition-colors">
                        <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" /></svg>
                    </button>
                </div>

                <div className="p-8 overflow-y-auto">
                    {/* Status Badge */}
                    <div className="mb-8 flex justify-between items-start">
                        <div>
                            <p className="text-sm font-bold text-slate-400 uppercase tracking-wide mb-1">Status</p>
                            <span className={`px-3 py-1 rounded-full text-sm font-bold uppercase tracking-wide ${invoice.status === 'paid' ? 'bg-green-100 text-green-700' :
                                invoice.status === 'partial' ? 'bg-orange-100 text-orange-700' :
                                    invoice.status === 'sent' ? 'bg-blue-100 text-blue-700' : 'bg-slate-100 text-slate-600'
                                }`}>
                                {invoice.status}
                            </span>
                        </div>
                        <div className="text-right">
                            <p className="text-sm font-bold text-slate-400 uppercase tracking-wide mb-1">Due Date</p>
                            <p className="text-slate-900 font-medium">
                                {invoice.due_date ? new Date(invoice.due_date).toLocaleDateString() : 'No Due Date'}
                            </p>
                        </div>
                    </div>

                    {/* Line Items Table */}
                    <table className="w-full text-left mb-8">
                        <thead className="bg-slate-50 text-xs uppercase text-slate-500 font-semibold border-b border-slate-100">
                            <tr>
                                <th className="p-4 rounded-tl-lg">#</th>
                                <th className="p-4">Code</th>
                                <th className="p-4">Description</th>
                                <th className="p-4 text-center">Qty</th>
                                <th className="p-4 text-right">Unit Price</th>
                                <th className="p-4 text-right">Disc %</th>
                                <th className="p-4 text-right rounded-tr-lg">Total</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-50">
                            {invoice.items && invoice.items.length > 0 ? (
                                invoice.items.map((item, index) => (
                                    <tr key={item.id}>
                                        <td className="p-4 text-slate-400 font-mono text-xs">{index + 1}</td>
                                        <td className="p-4 text-slate-600 font-mono text-xs">{item.product_code || '-'}</td>
                                        <td className="p-4 font-medium text-slate-900">{item.description}</td>
                                        <td className="p-4 text-center text-slate-600">{item.quantity}</td>
                                        <td className="p-4 text-right text-slate-600">${item.unit_price.toFixed(2)}</td>
                                        <td className="p-4 text-right text-slate-500">{item.discount_percentage > 0 ? `${item.discount_percentage}%` : '-'}</td>
                                        <td className="p-4 text-right font-bold text-slate-900">${item.amount.toFixed(2)}</td>
                                    </tr>
                                ))
                            ) : (
                                <tr>
                                    <td colSpan="7" className="p-4 text-center text-slate-400 italic">No items found for this invoice.</td>
                                </tr>
                            )}
                        </tbody>
                    </table>

                    {/* Totals Summary */}
                    <div className="flex justify-end mb-8">
                        <div className="bg-slate-50 p-6 rounded-xl w-72 space-y-2">
                            <div className="flex justify-between text-slate-500">
                                <span>Subtotal</span>
                                <span>${Number(invoice.subtotal || invoice.total_amount).toFixed(2)}</span>
                            </div>
                            {(invoice.subtotal !== undefined || invoice.total_amount) && (
                                <>
                                    {invoice.apply_discount_notice && (
                                        <div className="flex justify-between text-slate-500 text-sm">
                                            <span>Discount Notice ({invoice.discount_notice_rate || 1}%)</span>
                                            <span className="text-red-500">-${(Number(invoice.subtotal || invoice.total_amount) * ((invoice.discount_notice_rate || 1) / 100)).toFixed(2)}</span>
                                        </div>
                                    )}
                                    {invoice.apply_tax && (
                                        <div className="flex justify-between text-slate-500 text-sm border-b border-slate-200 pb-2 mb-2">
                                            <span>Tax ({invoice.tax_rate || 14}%)</span>
                                            <span>${Number(invoice.tax_amount).toFixed(2)}</span>
                                        </div>
                                    )}
                                </>
                            )}
                            <div className="flex justify-between items-center text-xl font-bold text-slate-900 mt-2 border-t pt-2">
                                <span>Total</span>
                                <span>${Number(invoice.total_amount).toFixed(2)}</span>
                            </div>

                            {/* Partial Payment Info */}
                            {(invoice.status === 'partial' || invoice.amount_residual < invoice.total_amount) && invoice.status !== 'draft' && (
                                <>
                                    <div className="flex justify-between text-green-600 text-sm font-medium mt-1">
                                        <span>Amount Paid</span>
                                        <span>${(Number(invoice.total_amount) - (Number(invoice.amount_residual || (invoice.status === 'paid' ? 0 : invoice.total_amount)))).toFixed(2)}</span>
                                    </div>
                                    <div className="flex justify-between text-orange-600 text-lg font-bold mt-1">
                                        <span>Amount Due</span>
                                        <span>${Number(invoice.amount_residual || (invoice.status === 'paid' ? 0 : invoice.total_amount)).toFixed(2)}</span>
                                    </div>
                                </>
                            )}
                        </div>
                    </div>

                    {/* Notes Section */}
                    {invoice.notes && (
                        <div className="bg-yellow-50 border border-yellow-100 p-4 rounded-xl">
                            <h4 className="text-xs font-bold text-yellow-600 uppercase mb-2">Notes / Terms</h4>
                            <p className="text-sm text-yellow-800 whitespace-pre-wrap">{invoice.notes}</p>
                        </div>
                    )}
                </div>

                <div className="p-6 bg-slate-50 border-t border-slate-100 rounded-b-2xl flex justify-between">
                    <button className="text-red-500 text-sm font-medium hover:underline">Download PDF</button>
                    <div className="space-x-4">
                        {invoice.status !== 'paid' && (
                            <button
                                onClick={() => setShowPaymentModal(true)}
                                className="bg-green-600 text-white px-6 py-2 rounded-lg font-medium hover:bg-green-700 transition-colors"
                            >
                                Register Payment
                            </button>
                        )}
                        <button onClick={onClose} className="bg-slate-900 text-white px-6 py-2 rounded-lg font-medium hover:bg-slate-800 transition-colors">
                            Close
                        </button>
                    </div>
                </div>

                {/* Payment Modal */}
                {showPaymentModal && (
                    <div className="fixed inset-0 bg-black/60 z-[60] flex items-center justify-center p-4">
                        <div className="bg-white rounded-xl shadow-xl p-6 w-full max-w-md">
                            <h3 className="text-lg font-bold mb-4">Register Payment</h3>
                            {
                                statusMsg && (
                                    <div className={`p-3 mb-4 rounded text-sm font-bold ${statusMsg.type === 'success' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}`}>
                                        {statusMsg.text}
                                    </div>
                                )
                            }
                            <form onSubmit={handlePaymentSubmit} className="space-y-4">
                                <div>
                                    <div className="flex justify-between items-center mb-1">
                                        <label className="block text-sm font-medium text-gray-700">Amount</label>
                                        <span className="text-xs text-orange-600 font-bold">
                                            Due: ${Number(invoice.amount_residual ?? (invoice.status === 'paid' ? 0 : invoice.total_amount)).toFixed(2)}
                                        </span>
                                    </div>
                                    <input
                                        type="number"
                                        step="0.01"
                                        className="w-full border rounded p-2"
                                        value={paymentData.amount}
                                        onChange={e => setPaymentData({ ...paymentData, amount: e.target.value })}
                                        required
                                    />
                                </div>
                                <div>
                                    <label className="block text-sm font-medium text-gray-700 mb-1">Payment Date</label>
                                    <input
                                        type="date"
                                        className="w-full border rounded p-2"
                                        value={paymentData.date}
                                        onChange={e => setPaymentData({ ...paymentData, date: e.target.value })}
                                        required
                                    />
                                </div>
                                <div>
                                    <label className="block text-sm font-medium text-gray-700 mb-1">Payment Account</label>
                                    <select
                                        className="w-full border rounded p-2"
                                        value={paymentData.journal_id}
                                        onChange={e => setPaymentData({ ...paymentData, journal_id: e.target.value })}
                                        required
                                    >
                                        <option value="">Select Account...</option>
                                        {journals.map(j => (
                                            <option key={j.id} value={j.id}>{getJournalLabel(j)}</option>
                                        ))}
                                    </select>
                                </div>
                                <div className="flex justify-end gap-3 pt-4">
                                    <button
                                        type="button"
                                        onClick={() => setShowPaymentModal(false)}
                                        className="text-gray-500 hover:text-gray-700"
                                    >Cancel</button>
                                    <button
                                        type="submit"
                                        disabled={submitting}
                                        className={`px-4 py-2 rounded font-medium text-white transition-opacity ${submitting ? 'bg-green-400 cursor-not-allowed' : 'bg-green-600 hover:bg-green-700'}`}
                                    >
                                        {submitting ? 'Registering...' : 'Pay'}
                                    </button>
                                </div>
                            </form>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
};
