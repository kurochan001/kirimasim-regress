// Copyright (c) 2026 The kirimasim-regress Authors
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

// A FIFO with four entries of eight bits. A push into a full FIFO and a pop from an empty one have no effect.
module fifo (
  input  logic       clk, rst, push, pop,
  input  logic [7:0] din,
  output logic [7:0] dout,
  output logic       full, empty,
  output logic [2:0] count
);
  logic [7:0] memory [4];
  logic [1:0] write_at, read_at;

  assign full  = count == 4;
  assign empty = count == 0;
  assign dout  = memory[read_at];

  always_ff @(posedge clk)
    if (rst) begin
      write_at <= 0;
      read_at  <= 0;
      count    <= 0;
    end else begin
      if (push && !full) begin
        memory[write_at] <= din;
        write_at <= write_at + 1;
      end
      if (pop && !empty) read_at <= read_at + 1;
      case ({push && !full, pop && !empty})
        2'b10:   count <= count + 1;
        2'b01:   count <= count - 1;
        default: ;
      endcase
    end
endmodule
