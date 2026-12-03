import type {Ticket} from './api';
import {TicketSLA} from '../TicketSLA';
export function TicketSLAInfo({ticket}:{ticket:Ticket}) {return <TicketSLA ticket={ticket} title="SLA của yêu cầu"/>;}
