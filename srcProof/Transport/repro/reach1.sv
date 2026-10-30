module snd(input [3:0] p); endmodule
module rcv(input [3:0] q); endmodule
module top(input [7:0] in);
  snd z_send(.p(in));
  rcv a_recv(.q(z_send.p));
endmodule
