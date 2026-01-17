import React, { useState, useEffect } from 'react';
import { fetchSalesOrders, confirmSalesOrder, updateSalesOrder, createInvoiceFromOrder, fetchContacts } from '../../api';
import InvoiceDetails from '../InvoiceDetails';

const SalesDashboard = ({ token, onCreateClick }) => {
    const [orders, setOrders] = useState([]);
    const [loading, setLoading] = useState(true);
    const [selectedInvoice, setSelectedInvoice] = useState(null);
    const [contacts, setContacts] = useState([]);

    const loadOrders = async () => {
        try {
            const data = await fetchSalesOrders(token);
            setOrders(data);
        } catch (err) {
            console.error("Failed to load orders", err);
        } finally {
            setLoading(false);
        }
    };

    const loadContacts = async () => {
        try {
            const data = await fetchContacts(token);
            setContacts(data);
        } catch (err) {
            console.error("Failed to load contacts", err);
        }
    };

    useEffect(() => {
        loadOrders();
        loadContacts();
    }, [token]);

    const handleConfirm = async (e, orderId) => {
        e.preventDefault();
        console.log(`[SalesDashboard] Clicked Confirm for ${orderId}`);
        // if (!window.confirm("Confirm this order?")) return;
        try {
            console.log("[SalesDashboard] Sending API Request...");
            await confirmSalesOrder(token, orderId);
            console.log("[SalesDashboard] Success. Refreshing...");
            loadOrders();
        } catch (err) {
            console.error("[SalesDashboard] Failed:", err);
            alert("Failed to confirm order: " + err.message);
        }
    };

    const handleCreateInvoice = async (e, orderId) => {
        e.preventDefault();
        // if (!window.confirm("Create Invoice for this order?")) return;
        console.log(`[SalesDashboard] Creating Invoice for ${orderId}`);
        try {
            const move = await createInvoiceFromOrder(token, orderId);

            // Map Move (Journal Entry) to Invoice format for generic InvoiceDetails component
            const mappedInvoice = {
                id: move.id,
                status: move.state,
                due_date: move.date, // Default to move date if due_date unavailable
                subtotal: move.amount_untaxed,
                total_amount: move.amount_total,
                amount_residual: move.amount_residual, // Pass residual to InvoiceDetails
                contact_id: move.partner_id,
                items: move.lines
                    .filter(l => l.credit > 0) // Revenue lines typically carry the credit in an invoice
                    .map(l => ({
                        product_code: '', // Not in move line directly, optional
                        description: l.name,
                        quantity: l.quantity,
                        unit_price: l.price_unit,
                        amount: l.credit,
                        discount_percentage: l.discount
                    }))
            };

            alert("Invoice created successfully!");
            setSelectedInvoice(mappedInvoice);
            loadOrders();
        } catch (err) {
            alert("Failed to create invoice: " + err.message);
        }
    };

    const getPaymentStatusStyle = (status) => {
        switch (status) {
            case 'paid': return 'bg-green-100 text-green-700';
            case 'partial': return 'bg-yellow-100 text-yellow-700';
            default: return 'bg-red-100 text-red-700';
        }
    };

    if (loading) return <div className="p-8">Loading Sales...</div>;

    return (
        <div className="p-8 bg-gray-50 min-h-screen">
            <div className="flex justify-between items-center mb-6">
                <h1 className="text-3xl font-bold text-gray-800">Sales Orders</h1>
                <button
                    onClick={onCreateClick}
                    className="bg-purple-600 text-white px-4 py-2 rounded-lg hover:bg-purple-700 transition"
                >
                    + Create Quote
                </button>
            </div>

            <div className="bg-white rounded-xl shadow-sm overflow-hidden">
                <table className="w-full text-left">
                    <thead className="bg-gray-100 border-b">
                        <tr>
                            <th className="p-4 font-semibold text-gray-600">Order Ref</th>
                            <th className="p-4 font-semibold text-gray-600">State</th>
                            <th className="p-4 font-semibold text-gray-600">Payment</th>
                            <th className="p-4 font-semibold text-gray-600">Due Date</th>
                            <th className="p-4 font-semibold text-gray-600">Total</th>
                            <th className="p-4 font-semibold text-gray-600">Date</th>
                            <th className="p-4 font-semibold text-gray-600">Actions</th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                        {orders.map(order => (
                            <tr key={order.id} className="hover:bg-gray-50 transition">
                                <td className="p-4 font-medium text-gray-800">{order.name}</td>
                                <td className="p-4">
                                    <span className={`px-2 py-1 rounded text-xs font-semibold ${order.state === 'sale' ? 'bg-green-100 text-green-700' :
                                        order.state === 'cancel' ? 'bg-red-100 text-red-700' :
                                            'bg-blue-100 text-blue-700'
                                        }`}>
                                        {order.state.toUpperCase()}
                                    </span>
                                </td>
                                <td className="p-4">
                                    <span className={`px-2 py-1 rounded text-xs font-semibold ${getPaymentStatusStyle(order.payment_status)}`}>
                                        {(order.payment_status || 'unpaid').toUpperCase()}
                                    </span>
                                </td>
                                <td className="p-4 text-gray-500 text-sm">
                                    {order.due_date ? new Date(order.due_date).toLocaleDateString() : '-'}
                                </td>
                                <td className="p-4 font-medium">${order.amount_total.toFixed(2)}</td>
                                <td className="p-4 text-gray-500">{new Date(order.created_at).toLocaleDateString()}</td>
                                <td className="p-4 space-x-2">
                                    <button
                                        type="button"
                                        onClick={(e) => handleConfirm(e, order.id)}
                                        className="text-green-600 hover:text-green-800 text-sm font-medium"
                                    >
                                        Confirm
                                    </button>
                                    {order.state === 'sale' && order.invoice_status !== 'invoiced' && (
                                        <button
                                            type="button"
                                            onClick={(e) => handleCreateInvoice(e, order.id)}
                                            className="text-purple-600 hover:text-purple-800 text-sm font-medium"
                                        >
                                            Create Invoice
                                        </button>
                                    )}
                                    {order.invoice_status === 'invoiced' && (
                                        <span className="text-gray-400 text-sm font-medium italic">
                                            Invoiced
                                        </span>
                                    )}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
                {orders.length === 0 && (
                    <div className="p-8 text-center text-gray-500">No sales orders found. Create one to get started.</div>
                )}
            </div>

            {selectedInvoice && (
                <InvoiceDetails
                    invoice={selectedInvoice}
                    contact={contacts.find(c => c.id === selectedInvoice.contact_id)}
                    token={token}
                    onClose={() => setSelectedInvoice(null)}
                />
            )}
        </div>
    );
};

export default SalesDashboard;
